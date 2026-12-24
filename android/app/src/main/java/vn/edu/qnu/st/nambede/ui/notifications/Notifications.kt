package vn.edu.qnu.st.nambede.ui.notifications

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.Done
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.time.Instant
import kotlin.coroutines.cancellation.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import vn.edu.qnu.st.nambede.data.ApiClient
import vn.edu.qnu.st.nambede.data.AppNotification
import vn.edu.qnu.st.nambede.data.Inbox
import vn.edu.qnu.st.nambede.data.errorText
import vn.edu.qnu.st.nambede.ui.LocalSnackbar
import vn.edu.qnu.st.nambede.ui.common.EmptyView
import vn.edu.qnu.st.nambede.ui.common.ErrorView
import vn.edu.qnu.st.nambede.ui.common.LoadingView
import vn.edu.qnu.st.nambede.ui.common.Remote
import vn.edu.qnu.st.nambede.ui.common.timeAgo
import vn.edu.qnu.st.nambede.ui.theme.Amber

/** How often the bell asks for new notifications while the app is on screen, same as the web app. */
const val NOTIFICATION_REFRESH_MS = 60_000L

/** Notifications fetched per call (the service allows 1 to 100). */
private const val LIMIT = 30

/**
 * Notification Service (/notifications): new exercises and due dates coming up.
 * One instance for the bell in the top bar and the notification screen, so both show the same unread count.
 */
class NotificationsViewModel(private val client: ApiClient) : ViewModel() {
    private val _state = MutableStateFlow(Remote<Inbox>())
    val state: StateFlow<Remote<Inbox>> = _state.asStateFlow()

    /**
     * [quiet] is the timer and opening the screen: no spinner, and a failure keeps the notifications already shown
     * (the bell then simply keeps its last count). Pull to refresh and "Thử lại" show the spinner and the error.
     */
    fun load(quiet: Boolean = false) {
        viewModelScope.launch {
            if (!quiet) _state.update { it.copy(loading = true, error = null) }
            try {
                val inbox = client.call { notifications(LIMIT) }
                _state.value = Remote(data = inbox, loading = false)
            } catch (failure: CancellationException) {
                throw failure
            } catch (failure: Exception) {
                if (!quiet || _state.value.data == null) _state.update { it.copy(loading = false, error = errorText(failure)) }
            }
        }
    }

    /** Marks [item] read at once, then tells the service; if that fails, the next load shows it unread again. */
    fun markRead(item: AppNotification) {
        if (item.read) return
        _state.update { state -> state.copy(data = state.data?.markRead(item.id)) }
        viewModelScope.launch {
            try {
                client.call { readNotification(item.id) }
            } catch (failure: CancellationException) {
                throw failure
            } catch (_: Exception) {
                load(quiet = true)
            }
        }
    }

    fun markAllRead(onError: (String) -> Unit) {
        val before = _state.value.data ?: return
        if (before.unread == 0) return
        _state.update { it.copy(data = before.markAllRead()) }
        viewModelScope.launch {
            try {
                client.call { readAllNotifications() }
            } catch (failure: CancellationException) {
                throw failure
            } catch (failure: Exception) {
                onError(errorText(failure))
                load(quiet = true)
            }
        }
    }
}

/** "/exercises/4" (the web page the notification points to) gives exercise 4, opened on the "Làm bài tập" screen. */
fun exerciseIdOf(link: String?): Long? = link?.let { Regex("^/exercises/(\\d+)/?$").find(it) }?.groupValues?.get(1)?.toLongOrNull()

@Composable
fun NotificationsRoute(viewModel: NotificationsViewModel, onOpenExercise: (Long) -> Unit) {
    LaunchedEffect(Unit) { viewModel.load(quiet = true) }
    val state by viewModel.state.collectAsState()
    val snackbar = LocalSnackbar.current
    val scope = rememberCoroutineScope()
    NotificationsContent(
        state = state,
        onRefresh = { viewModel.load() },
        onOpen = { item ->
            viewModel.markRead(item)
            exerciseIdOf(item.link)?.let(onOpenExercise)
        },
        onReadAll = { viewModel.markAllRead { error -> scope.launch { snackbar.showSnackbar(error) } } },
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NotificationsContent(
    state: Remote<Inbox>,
    onRefresh: () -> Unit,
    onOpen: (AppNotification) -> Unit,
    onReadAll: () -> Unit,
    now: Instant = Instant.now(),
) {
    val inbox = state.data
    when {
        inbox == null && state.error != null -> ErrorView(state.error, onRetry = onRefresh)
        inbox == null -> LoadingView()
        else -> PullToRefreshBox(isRefreshing = state.loading, onRefresh = onRefresh, modifier = Modifier.fillMaxSize()) {
            LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                item {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            if (inbox.unread > 0) "${inbox.unread} thông báo chưa đọc" else "Bạn đã đọc hết thông báo.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.weight(1f),
                        )
                        if (inbox.unread > 0) {
                            TextButton(onClick = onReadAll) {
                                Icon(Icons.Filled.Done, contentDescription = null, modifier = Modifier.size(18.dp))
                                Spacer(Modifier.width(6.dp))
                                Text("Đọc tất cả")
                            }
                        }
                    }
                }
                if (inbox.items.isEmpty()) {
                    item { EmptyView("Chưa có thông báo nào", "Khi giảng viên giao bài hoặc bài sắp hết hạn mà bạn chưa nộp, thông báo sẽ hiện ở đây.") }
                }
                items(inbox.items, key = { it.id }) { item -> NotificationCard(item, now, onClick = { onOpen(item) }) }
                if (state.error != null) {
                    item { Text(state.error, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
                }
            }
        }
    }
}

@Composable
private fun NotificationCard(item: AppNotification, now: Instant, onClick: () -> Unit) {
    val dueSoon = item.kind == "EXERCISE_DUE_SOON"
    val tint = if (dueSoon) Amber else MaterialTheme.colorScheme.primary
    OutlinedCard(
        onClick = onClick,
        colors = if (item.read) CardDefaults.outlinedCardColors() else CardDefaults.outlinedCardColors(containerColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.06f)),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(Modifier.padding(14.dp), verticalAlignment = Alignment.Top) {
            Surface(color = tint.copy(alpha = 0.14f), contentColor = tint, shape = CircleShape) {
                Icon(if (dueSoon) Icons.Filled.DateRange else Icons.AutoMirrored.Filled.List, contentDescription = null, modifier = Modifier.padding(8.dp).size(20.dp))
            }
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(item.title, style = MaterialTheme.typography.titleSmall, fontWeight = if (item.read) FontWeight.Normal else FontWeight.SemiBold)
                Text(item.body, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(timeAgo(item.createdAt, now), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 4.dp))
            }
            if (!item.read) {
                Spacer(Modifier.width(8.dp))
                Surface(
                    color = MaterialTheme.colorScheme.primary,
                    shape = CircleShape,
                    modifier = Modifier.padding(top = 6.dp).size(8.dp).clearAndSetSemantics { contentDescription = "Chưa đọc" },
                ) {}
            }
        }
    }
}

/** Bell in the top bar with the unread count (9+ above nine). Without a count when the service cannot be reached. */
@Composable
fun NotificationBell(unread: Int, onClick: () -> Unit) {
    IconButton(onClick = onClick) {
        BadgedBox(badge = { if (unread > 0) Badge { Text(if (unread > 9) "9+" else unread.toString()) } }) {
            Icon(Icons.Filled.Notifications, contentDescription = if (unread > 0) "Thông báo, $unread chưa đọc" else "Thông báo")
        }
    }
}
