package vn.edu.qnu.st.nambede.ui.practice

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlin.coroutines.cancellation.CancellationException
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import vn.edu.qnu.st.nambede.AppContainer
import vn.edu.qnu.st.nambede.data.ApiClient
import vn.edu.qnu.st.nambede.data.PracticeLimit
import vn.edu.qnu.st.nambede.data.PracticeRound
import vn.edu.qnu.st.nambede.data.PracticeStartRequest
import vn.edu.qnu.st.nambede.data.Topic
import vn.edu.qnu.st.nambede.data.errorText
import vn.edu.qnu.st.nambede.ui.common.EmptyView
import vn.edu.qnu.st.nambede.ui.common.ErrorView
import vn.edu.qnu.st.nambede.ui.common.LoadingView
import vn.edu.qnu.st.nambede.ui.common.LoadingViewModel
import vn.edu.qnu.st.nambede.ui.common.Remote
import vn.edu.qnu.st.nambede.ui.common.SectionTitle
import vn.edu.qnu.st.nambede.ui.common.StatusLabel
import vn.edu.qnu.st.nambede.ui.common.formatDateTime
import vn.edu.qnu.st.nambede.ui.common.formatScore
import vn.edu.qnu.st.nambede.ui.common.scoreColor
import vn.edu.qnu.st.nambede.ui.theme.Amber
import vn.edu.qnu.st.nambede.ui.theme.Emerald
import vn.edu.qnu.st.nambede.ui.theme.Sky

/** Round sizes; those above the account's limit are shown locked. */
val QUESTION_COUNTS = listOf(5, 10, 20, 30, 50)

/** Points rules from the architecture document. */
val POINT_RULES = listOf("Hoàn thành bài tập" to 20, "Hoàn thành lượt luyện tập" to 10, "Mỗi câu trả lời đúng" to 1)

data class PracticeSetup(val limit: PracticeLimit, val topics: List<Topic>, val rounds: List<PracticeRound>)

class PracticeViewModel(private val client: ApiClient) : LoadingViewModel<PracticeSetup>() {
    var mode by mutableStateOf("RANDOM")
    var topicId by mutableStateOf<Long?>(null)
    var count by mutableIntStateOf(10)
    var starting by mutableStateOf(false)
        private set
    var startError by mutableStateOf<String?>(null)
        private set

    /** /practice/limit makes Learning Service ask Auth Service whether the student is FREE (20 questions) or VIP (50). */
    override suspend fun fetch(): PracticeSetup = coroutineScope {
        val limit = async { client.call { practiceLimit() } }
        val topics = async { client.call { topics() } }
        val rounds = async { client.call { practiceRounds() } }
        PracticeSetup(limit.await(), topics.await(), rounds.await())
    }

    fun start(onStarted: (Long) -> Unit) {
        val setup = state.value.data ?: return
        val chosenTopic = topicId
        if (mode == "TOPIC" && chosenTopic == null) {
            startError = "Chọn chủ đề để luyện tập."
            return
        }
        starting = true
        startError = null
        viewModelScope.launch {
            try {
                val request = PracticeStartRequest(mode, if (mode == "TOPIC") chosenTopic else null, minOf(count, setup.limit.maxQuestions))
                onStarted(client.call { startPractice(request) }.sessionId)
            } catch (failure: CancellationException) {
                throw failure
            } catch (failure: Exception) {
                startError = errorText(
                    failure,
                    mapOf(
                        403 to "Tài khoản ${setup.limit.accountType} chỉ luyện tối đa ${setup.limit.maxQuestions} câu mỗi lượt.",
                        404 to "Không tìm thấy chủ đề này.",
                        409 to "Chưa có câu hỏi nào để luyện tập.",
                    ),
                )
            } finally {
                starting = false
            }
        }
    }
}

@Composable
fun PracticeRoute(container: AppContainer, onOpenRound: (Long) -> Unit) {
    val viewModel = viewModel { PracticeViewModel(container.client) }
    LaunchedEffect(Unit) { viewModel.load() }
    val state by viewModel.state.collectAsState()
    PracticeContent(
        state = state,
        mode = viewModel.mode,
        topicId = viewModel.topicId,
        count = viewModel.count,
        starting = viewModel.starting,
        startError = viewModel.startError,
        onModeChange = { viewModel.mode = it },
        onTopicChange = { viewModel.topicId = it },
        onCountChange = { viewModel.count = it },
        onStart = { viewModel.start(onOpenRound) },
        onRefresh = viewModel::load,
        onOpenRound = onOpenRound,
    )
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun PracticeContent(
    state: Remote<PracticeSetup>,
    mode: String,
    topicId: Long?,
    count: Int,
    starting: Boolean,
    startError: String?,
    onModeChange: (String) -> Unit,
    onTopicChange: (Long) -> Unit,
    onCountChange: (Int) -> Unit,
    onStart: () -> Unit,
    onRefresh: () -> Unit,
    onOpenRound: (Long) -> Unit,
) {
    val setup = state.data
    when {
        setup == null && state.error != null -> ErrorView(state.error, onRetry = onRefresh)
        setup == null -> LoadingView()
        else -> PullToRefreshBox(isRefreshing = state.loading, onRefresh = onRefresh, modifier = Modifier.fillMaxSize()) {
            val limit = setup.limit
            val questionCount = minOf(count, limit.maxQuestions)
            LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                item {
                    OutlinedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("Bắt đầu lượt mới", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                            Column(Modifier.selectableGroup()) {
                                ChoiceRow("Ngẫu nhiên", "Trộn câu hỏi của mọi chủ đề", mode == "RANDOM") { onModeChange("RANDOM") }
                                ChoiceRow("Theo chủ đề", "Chỉ câu hỏi của một chủ đề", mode == "TOPIC") { onModeChange("TOPIC") }
                            }
                            if (mode == "TOPIC") {
                                Text("Chủ đề", style = MaterialTheme.typography.labelLarge)
                                Column(Modifier.selectableGroup()) {
                                    setup.topics.forEach { topic ->
                                        ChoiceRow(topic.name, "${topic.questionCount} câu", topicId == topic.id, enabled = topic.questionCount > 0) { onTopicChange(topic.id) }
                                    }
                                }
                            }
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Text("Số câu", style = MaterialTheme.typography.labelLarge)
                                Spacer(Modifier.width(8.dp))
                                StatusLabel(limit.accountType, if (limit.accountType == "VIP") Amber else MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                QUESTION_COUNTS.forEach { value ->
                                    val locked = value > limit.maxQuestions
                                    FilterChip(
                                        selected = value == questionCount,
                                        onClick = { onCountChange(value) },
                                        enabled = !locked,
                                        label = { Text("$value câu") },
                                        leadingIcon = if (locked) {
                                            { Icon(Icons.Filled.Lock, contentDescription = "Cần gói VIP", modifier = Modifier.size(16.dp)) }
                                        } else {
                                            null
                                        },
                                    )
                                }
                            }
                            Text(
                                when {
                                    !limit.accountTypeChecked -> "Chưa kiểm tra được gói tài khoản với Auth Service, tạm tính là FREE: tối đa 20 câu mỗi lượt."
                                    limit.accountType == "VIP" -> "Tài khoản VIP: tối đa 50 câu mỗi lượt."
                                    else -> "Tài khoản FREE: tối đa 20 câu mỗi lượt. Tài khoản VIP được luyện tới 50 câu."
                                },
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            if (startError != null) Text(startError, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium)
                            Button(onClick = onStart, enabled = !starting, modifier = Modifier.fillMaxWidth().height(48.dp)) {
                                if (starting) CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp) else Text("Bắt đầu luyện tập")
                            }
                        }
                    }
                }
                item {
                    OutlinedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text("Điểm hoạt động", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                            POINT_RULES.forEach { (label, points) ->
                                Row {
                                    Text(label, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
                                    Text("+$points", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold, color = Emerald)
                                }
                            }
                        }
                    }
                }
                item { SectionTitle("Lượt gần đây") }
                if (setup.rounds.isEmpty()) {
                    item { EmptyView("Chưa có lượt luyện tập", "Lượt bạn đã làm sẽ hiện ở đây.") }
                }
                items(setup.rounds, key = { it.sessionId }) { round -> RoundRow(round, onOpenRound) }
            }
        }
    }
}

@Composable
private fun ChoiceRow(title: String, description: String, selected: Boolean, enabled: Boolean = true, onSelect: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().selectable(selected = selected, enabled = enabled, role = Role.RadioButton, onClick = onSelect).padding(vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        RadioButton(selected = selected, onClick = null, enabled = enabled)
        Spacer(Modifier.width(8.dp))
        Column {
            Text(title, style = MaterialTheme.typography.bodyLarge)
            Text(description, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun RoundRow(round: PracticeRound, onOpen: (Long) -> Unit) {
    OutlinedCard(onClick = { onOpen(round.sessionId) }, modifier = Modifier.fillMaxWidth()) {
        Row(Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(practiceTitle(round), style = MaterialTheme.typography.titleSmall)
                Text("${round.questionCount} câu · ${formatDateTime(round.startedAt)}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            val score = round.score
            if (round.status == "SUBMITTED" && score != null) {
                Column(horizontalAlignment = Alignment.End) {
                    Text(formatScore(score), style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, color = scoreColor(score))
                    Text("+${round.pointsEarned ?: 0} điểm", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            } else {
                StatusLabel("Đang làm", Sky)
            }
        }
    }
}

/** "Thì quá khứ đơn" or "Ngẫu nhiên". */
fun practiceTitle(round: PracticeRound): String = if (round.mode == "TOPIC") round.topicName ?: "Theo chủ đề" else "Ngẫu nhiên"
