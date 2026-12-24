package vn.edu.qnu.st.nambede.ui.practice

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlin.coroutines.cancellation.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import vn.edu.qnu.st.nambede.AppContainer
import vn.edu.qnu.st.nambede.data.ApiClient
import vn.edu.qnu.st.nambede.data.PracticeAnswer
import vn.edu.qnu.st.nambede.data.PracticeRound
import vn.edu.qnu.st.nambede.data.PracticeSubmitRequest
import vn.edu.qnu.st.nambede.data.errorText
import vn.edu.qnu.st.nambede.ui.LocalSnackbar
import vn.edu.qnu.st.nambede.ui.common.ErrorView
import vn.edu.qnu.st.nambede.ui.common.LoadingView
import vn.edu.qnu.st.nambede.ui.common.QuestionCard
import vn.edu.qnu.st.nambede.ui.common.ScoreCard
import vn.edu.qnu.st.nambede.ui.common.formatDateTime
import vn.edu.qnu.st.nambede.ui.theme.Emerald

data class PracticeRoundState(
    val round: PracticeRound? = null,
    val loading: Boolean = true,
    val error: String? = null,
    /** Chosen answers by question id, sent all at once when submitting */
    val answers: Map<Long, String> = emptyMap(),
    val submitting: Boolean = false,
    val message: String? = null,
)

class PracticeRoundViewModel(private val client: ApiClient, private val sessionId: Long) : ViewModel() {
    private val _state = MutableStateFlow(PracticeRoundState())
    val state: StateFlow<PracticeRoundState> = _state.asStateFlow()

    init {
        load()
    }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val round = client.call { practiceRound(sessionId) }
                _state.update { it.copy(round = round, loading = false) }
            } catch (failure: CancellationException) {
                throw failure
            } catch (failure: Exception) {
                val text = errorText(failure, mapOf(403 to "Đây không phải lượt luyện tập của bạn.", 404 to "Không tìm thấy lượt luyện tập."))
                _state.update { it.copy(loading = false, error = text) }
            }
        }
    }

    fun pick(questionId: Long, option: String) {
        _state.update { it.copy(answers = it.answers + (questionId to option)) }
    }

    /** Learning Service grades against the copy taken at the start, then adds +10 and +1 per correct answer. */
    fun submit() {
        _state.update { it.copy(submitting = true) }
        viewModelScope.launch {
            try {
                val answers = _state.value.answers.map { (questionId, option) -> PracticeAnswer(questionId, option) }
                val result = client.call { submitPractice(PracticeSubmitRequest(sessionId, answers)) }
                _state.update { it.copy(round = result, submitting = false, message = "+${result.pointsEarned ?: 0} điểm hoạt động") }
            } catch (failure: CancellationException) {
                throw failure
            } catch (failure: Exception) {
                _state.update { it.copy(submitting = false, message = errorText(failure, mapOf(409 to "Lượt luyện tập này đã được nộp."))) }
                load()
            }
        }
    }

    fun messageShown() {
        _state.update { it.copy(message = null) }
    }
}

@Composable
fun PracticeRoundRoute(container: AppContainer, sessionId: Long, onNewRound: () -> Unit) {
    val viewModel = viewModel(key = "practice-$sessionId") { PracticeRoundViewModel(container.client, sessionId) }
    val state by viewModel.state.collectAsState()
    val snackbar = LocalSnackbar.current
    LaunchedEffect(state.message) {
        state.message?.let {
            snackbar.showSnackbar(it)
            viewModel.messageShown()
        }
    }
    PracticeRoundContent(state, onPick = viewModel::pick, onSubmit = viewModel::submit, onRetry = viewModel::load, onNewRound = onNewRound)
}

@Composable
fun PracticeRoundContent(state: PracticeRoundState, onPick: (Long, String) -> Unit, onSubmit: () -> Unit, onRetry: () -> Unit, onNewRound: () -> Unit) {
    val round = state.round
    when {
        round == null && state.error != null -> ErrorView(state.error, onRetry = onRetry)
        round == null -> LoadingView()
        round.status == "SUBMITTED" -> PracticeResult(round, onNewRound)
        else -> PracticeInProgress(round, state.answers, state.submitting, onPick, onSubmit)
    }
}

@Composable
private fun PracticeResult(round: PracticeRound, onNewRound: () -> Unit) {
    LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item {
            Text("Luyện tập: ${practiceTitle(round)}", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
            round.submittedAt?.let { Text("Đã nộp lúc ${formatDateTime(it)}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant) }
        }
        item {
            ScoreCard(round.score ?: 0.0, round.correctCount ?: 0, round.questionCount) {
                Text("+${round.pointsEarned ?: 0} điểm hoạt động", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, color = Emerald)
                round.totalPoints?.let { Text("Tổng điểm của bạn: $it", style = MaterialTheme.typography.bodyMedium) }
                round.streak?.let { Text("Chuỗi ngày học: ${it.currentStreak} ngày (dài nhất ${it.longestStreak})", style = MaterialTheme.typography.bodyMedium) }
            }
        }
        item {
            OutlinedButton(onClick = onNewRound, modifier = Modifier.fillMaxWidth()) { Text("Luyện lượt mới") }
        }
        items(round.questions, key = { it.id }) { question -> QuestionCard(question, question.chosenOption, onPick = null) }
    }
}

@Composable
private fun PracticeInProgress(round: PracticeRound, answers: Map<Long, String>, submitting: Boolean, onPick: (Long, String) -> Unit, onSubmit: () -> Unit) {
    var confirm by rememberSaveable { mutableStateOf(false) }
    val answered = round.questions.count { answers.containsKey(it.id) }
    Column(Modifier.fillMaxSize()) {
        LazyColumn(Modifier.weight(1f), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            item {
                Text("Luyện tập: ${practiceTitle(round)}", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
                Text("${round.questionCount} câu. Chọn đáp án rồi bấm Nộp bài, mỗi lượt nộp một lần.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            items(round.questions, key = { it.id }) { question ->
                QuestionCard(question, answers[question.id], onPick = { onPick(question.id, it) }, enabled = !submitting)
            }
        }
        Surface(tonalElevation = 3.dp, shadowElevation = 6.dp) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("Đã trả lời $answered / ${round.questionCount} câu", style = MaterialTheme.typography.labelLarge)
                    LinearProgressIndicator(progress = { answered / maxOf(1, round.questionCount).toFloat() }, modifier = Modifier.padding(top = 6.dp).fillMaxWidth(0.8f))
                }
                Spacer(Modifier.width(12.dp))
                Button(onClick = { confirm = true }, enabled = !submitting) {
                    if (submitting) CircularProgressIndicator(Modifier.width(18.dp), strokeWidth = 2.dp) else Text("Nộp bài")
                }
            }
        }
    }
    if (confirm) {
        val blank = round.questionCount - answered
        AlertDialog(
            onDismissRequest = { confirm = false },
            title = { Text("Nộp lượt luyện tập?") },
            text = {
                Text(
                    if (blank > 0) "Bạn còn $blank câu chưa trả lời, các câu này sẽ tính là sai. Mỗi lượt chỉ nộp được một lần."
                    else "Mỗi lượt chỉ nộp được một lần. Sau khi nộp bạn sẽ thấy điểm, đáp án đúng và giải thích."
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    confirm = false
                    onSubmit()
                }) { Text("Nộp bài") }
            },
            dismissButton = { TextButton(onClick = { confirm = false }) { Text("Huỷ") } },
        )
    }
}
