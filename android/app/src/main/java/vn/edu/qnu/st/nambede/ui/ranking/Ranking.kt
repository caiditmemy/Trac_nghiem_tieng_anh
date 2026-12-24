package vn.edu.qnu.st.nambede.ui.ranking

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
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.Star
import androidx.compose.material.icons.filled.ThumbUp
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import vn.edu.qnu.st.nambede.AppContainer
import vn.edu.qnu.st.nambede.data.ApiClient
import vn.edu.qnu.st.nambede.data.PointEntry
import vn.edu.qnu.st.nambede.data.RankingEntry
import vn.edu.qnu.st.nambede.data.User
import vn.edu.qnu.st.nambede.data.WeeklyRanking
import vn.edu.qnu.st.nambede.ui.common.EmptyView
import vn.edu.qnu.st.nambede.ui.common.ErrorView
import vn.edu.qnu.st.nambede.ui.common.LoadingView
import vn.edu.qnu.st.nambede.ui.common.LoadingViewModel
import vn.edu.qnu.st.nambede.ui.common.Remote
import vn.edu.qnu.st.nambede.ui.common.SectionTitle
import vn.edu.qnu.st.nambede.ui.common.StatCard
import vn.edu.qnu.st.nambede.ui.common.StatusLabel
import vn.edu.qnu.st.nambede.ui.common.formatDateTime
import vn.edu.qnu.st.nambede.ui.common.shortDay
import vn.edu.qnu.st.nambede.ui.practice.POINT_RULES
import vn.edu.qnu.st.nambede.ui.theme.Amber
import vn.edu.qnu.st.nambede.ui.theme.Emerald
import vn.edu.qnu.st.nambede.ui.theme.Violet

class RankingViewModel(private val client: ApiClient) : LoadingViewModel<WeeklyRanking>() {
    override suspend fun fetch(): WeeklyRanking = client.call { ranking(10) }
}

@Composable
fun RankingRoute(container: AppContainer, user: User) {
    val viewModel = viewModel { RankingViewModel(container.client) }
    LaunchedEffect(Unit) { viewModel.load() }
    val state by viewModel.state.collectAsState()
    RankingContent(state, user.id, onRefresh = viewModel::load)
}

/** "Bài tập: Bài 2", "Luyện tập: Thì quá khứ đơn", "Luyện tập ngẫu nhiên". */
fun pointLabel(entry: PointEntry): String = when {
    entry.reason == "EXERCISE" -> "Bài tập: ${entry.detail ?: "đã nộp"}"
    entry.detail != null -> "Luyện tập: ${entry.detail}"
    else -> "Luyện tập ngẫu nhiên"
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun RankingContent(state: Remote<WeeklyRanking>, userId: Long, onRefresh: () -> Unit) {
    val ranking = state.data
    when {
        ranking == null && state.error != null -> ErrorView(state.error, onRetry = onRefresh)
        ranking == null -> LoadingView()
        else -> PullToRefreshBox(isRefreshing = state.loading, onRefresh = onRefresh, modifier = Modifier.fillMaxSize()) {
            LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                item {
                    Text("Bảng xếp hạng tuần", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
                    Text(
                        "Từ thứ Hai ${shortDay(ranking.weekStart)} đến Chủ nhật ${shortDay(ranking.weekEnd)}, tính lại từ đầu mỗi tuần.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                ranking.me?.let { me ->
                    item {
                        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            StatCard("Hạng tuần này", me.rank?.let { "#$it" } ?: "—", if (me.rank != null) "Toàn hệ thống" else "Chưa có điểm", Icons.Filled.ThumbUp, Amber, Modifier.weight(1f))
                            StatCard("Điểm tuần này", me.weekPoints.toString(), "Tổng điểm ${me.totalPoints}", Icons.Filled.Star, Emerald, Modifier.weight(1f))
                        }
                    }
                }
                item { SectionTitle("Top 10 tuần này") }
                if (ranking.entries.isEmpty()) {
                    item { EmptyView("Tuần này chưa có ai ghi điểm", "Luyện tập hoặc nộp bài tập để có tên trên bảng xếp hạng.") }
                }
                items(ranking.entries, key = { it.studentId }) { entry -> RankingRow(entry, isMe = entry.studentId == userId) }
                item {
                    OutlinedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text("Cách tính điểm", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                            POINT_RULES.forEach { (label, points) ->
                                Row {
                                    Text(label, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
                                    Text("+$points", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold, color = Emerald)
                                }
                            }
                        }
                    }
                }
                val recent = ranking.me?.recent.orEmpty()
                if (recent.isNotEmpty()) {
                    item { SectionTitle("Điểm gần đây của bạn") }
                    items(recent) { entry ->
                        Row(Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f)) {
                                Text(pointLabel(entry), style = MaterialTheme.typography.bodyMedium)
                                Text(formatDateTime(entry.createdAt), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                            Text("+${entry.points}", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold, color = Emerald)
                        }
                    }
                }
                if (state.error != null) {
                    item { Text(state.error, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
                }
            }
        }
    }
}

private val MEDALS = mapOf(1 to Color(0xFFF59E0B), 2 to Color(0xFF94A3B8), 3 to Color(0xFFEA580C))

@Composable
private fun RankingRow(entry: RankingEntry, isMe: Boolean) {
    val medal = MEDALS[entry.rank]
    Surface(
        shape = RoundedCornerShape(12.dp),
        color = if (isMe) MaterialTheme.colorScheme.primary.copy(alpha = 0.08f) else MaterialTheme.colorScheme.surface,
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(Modifier.padding(horizontal = 12.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            Surface(shape = CircleShape, color = medal?.copy(alpha = 0.18f) ?: MaterialTheme.colorScheme.surfaceVariant, contentColor = medal ?: MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(32.dp)) {
                Text(entry.rank.toString(), textAlign = TextAlign.Center, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 6.dp))
            }
            Spacer(Modifier.width(12.dp))
            Text(entry.fullName ?: "Sinh viên #${entry.studentId}", style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium, modifier = Modifier.weight(1f))
            if (isMe) {
                StatusLabel("Bạn", MaterialTheme.colorScheme.primary)
                Spacer(Modifier.width(8.dp))
            }
            Text("${entry.points} điểm", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold, color = Violet)
        }
    }
}
