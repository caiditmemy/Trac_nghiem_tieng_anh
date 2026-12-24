package vn.edu.qnu.st.nambede.ui.vocabulary

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlin.coroutines.cancellation.CancellationException
import kotlinx.coroutines.launch
import vn.edu.qnu.st.nambede.AppContainer
import vn.edu.qnu.st.nambede.data.ApiClient
import vn.edu.qnu.st.nambede.data.Vocabulary
import vn.edu.qnu.st.nambede.data.VocabularyRequest
import vn.edu.qnu.st.nambede.data.errorText
import vn.edu.qnu.st.nambede.ui.LocalSnackbar
import vn.edu.qnu.st.nambede.ui.common.EmptyView
import vn.edu.qnu.st.nambede.ui.common.ErrorView
import vn.edu.qnu.st.nambede.ui.common.LoadingView
import vn.edu.qnu.st.nambede.ui.common.LoadingViewModel
import vn.edu.qnu.st.nambede.ui.common.Remote

/** The student's own vocabulary notebook (Learning Service /vocabularies), same as on the web. */
class VocabularyViewModel(private val client: ApiClient) : LoadingViewModel<List<Vocabulary>>() {
    var saving by mutableStateOf(false)
        private set
    var formError by mutableStateOf<String?>(null)
        private set

    override suspend fun fetch(): List<Vocabulary> = client.call { vocabularies() }

    /** Adds a word, or saves the one being edited. A new word also counts as a learning day for the streak. */
    fun save(editing: Vocabulary?, word: String, meaning: String, example: String, onSaved: (Vocabulary) -> Unit) {
        if (word.isBlank() || meaning.isBlank()) {
            formError = "Nhập từ và nghĩa của từ."
            return
        }
        saving = true
        formError = null
        viewModelScope.launch {
            try {
                val body = VocabularyRequest(word.trim(), meaning.trim(), example.trim().ifEmpty { null })
                val saved = if (editing == null) client.call { addWord(body) } else client.call { updateWord(editing.id, body) }
                onSaved(saved)
                load()
            } catch (failure: CancellationException) {
                throw failure
            } catch (failure: Exception) {
                formError = errorText(failure, mapOf(409 to "Từ này đã có trong sổ của bạn."))
            } finally {
                saving = false
            }
        }
    }

    fun clearFormError() {
        formError = null
    }

    fun delete(word: Vocabulary, onDone: (error: String?) -> Unit) {
        viewModelScope.launch {
            try {
                client.call { deleteWord(word.id) }
                onDone(null)
                load()
            } catch (failure: CancellationException) {
                throw failure
            } catch (failure: Exception) {
                onDone(errorText(failure))
            }
        }
    }
}

@Composable
fun VocabularyRoute(container: AppContainer) {
    val viewModel = viewModel { VocabularyViewModel(container.client) }
    LaunchedEffect(Unit) { viewModel.load() }
    val state by viewModel.state.collectAsState()
    val snackbar = LocalSnackbar.current
    val scope = rememberCoroutineScope()
    var search by rememberSaveable { mutableStateOf("") }
    var hideMeanings by rememberSaveable { mutableStateOf(false) }
    var revealed by remember { mutableStateOf(setOf<Long>()) }
    // The word in the add / edit dialog: null = closed, a Vocabulary with id 0 = new word
    var editing by remember { mutableStateOf<Vocabulary?>(null) }
    var deleting by remember { mutableStateOf<Vocabulary?>(null) }

    VocabularyContent(
        state = state,
        search = search,
        onSearchChange = { search = it },
        hideMeanings = hideMeanings,
        onToggleHide = {
            hideMeanings = !hideMeanings
            revealed = emptySet()
        },
        revealed = revealed,
        onReveal = { revealed = revealed + it },
        onAdd = {
            viewModel.clearFormError()
            editing = NEW_WORD
        },
        onEdit = {
            viewModel.clearFormError()
            editing = it
        },
        onDelete = { deleting = it },
        onRefresh = viewModel::load,
    )

    editing?.let { word ->
        WordDialog(
            initial = word.takeIf { it.id != 0L },
            saving = viewModel.saving,
            error = viewModel.formError,
            onSave = { text, meaning, example ->
                viewModel.save(word.takeIf { it.id != 0L }, text, meaning, example) { saved ->
                    editing = null
                    scope.launch { snackbar.showSnackbar(if (word.id == 0L) "Đã lưu từ ${saved.word}" else "Đã lưu thay đổi") }
                }
            },
            onDismiss = { editing = null },
        )
    }
    deleting?.let { word ->
        AlertDialog(
            onDismissRequest = { deleting = null },
            title = { Text("Xóa từ này?") },
            text = { Text("Từ ${word.word} sẽ bị xóa khỏi sổ từ vựng của bạn.") },
            confirmButton = {
                TextButton(onClick = {
                    deleting = null
                    viewModel.delete(word) { error -> scope.launch { snackbar.showSnackbar(error ?: "Đã xóa từ ${word.word}") } }
                }) { Text("Xóa") }
            },
            dismissButton = { TextButton(onClick = { deleting = null }) { Text("Huỷ") } },
        )
    }
}

private val NEW_WORD = Vocabulary(id = 0, word = "", meaning = "")

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun VocabularyContent(
    state: Remote<List<Vocabulary>>,
    search: String,
    onSearchChange: (String) -> Unit,
    hideMeanings: Boolean,
    onToggleHide: () -> Unit,
    revealed: Set<Long>,
    onReveal: (Long) -> Unit,
    onAdd: () -> Unit,
    onEdit: (Vocabulary) -> Unit,
    onDelete: (Vocabulary) -> Unit,
    onRefresh: () -> Unit,
) {
    val words = state.data
    when {
        words == null && state.error != null -> ErrorView(state.error, onRetry = onRefresh)
        words == null -> LoadingView()
        else -> Box(Modifier.fillMaxSize()) {
            val query = search.trim().lowercase()
            val visible = words.filter { word -> query.isEmpty() || listOfNotNull(word.word, word.meaning, word.example).any { it.lowercase().contains(query) } }
            PullToRefreshBox(isRefreshing = state.loading, onRefresh = onRefresh, modifier = Modifier.fillMaxSize()) {
                LazyColumn(contentPadding = PaddingValues(start = 16.dp, top = 16.dp, end = 16.dp, bottom = 96.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    item {
                        Text("Sổ từ vựng", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
                        Text("Sổ từ riêng của bạn. Lưu từ mới khi học, che nghĩa để tự kiểm tra.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    item {
                        OutlinedTextField(
                            value = search,
                            onValueChange = onSearchChange,
                            placeholder = { Text("Tìm từ, nghĩa, ví dụ") },
                            leadingIcon = { Icon(Icons.Filled.Search, contentDescription = null) },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                    item {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            FilterChip(selected = hideMeanings, onClick = onToggleHide, label = { Text("Che nghĩa") })
                            Spacer(Modifier.weight(1f))
                            Text("${visible.size} / ${words.size} từ", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                    if (visible.isEmpty()) {
                        item {
                            if (words.isEmpty()) EmptyView("Sổ từ vựng còn trống", "Gặp từ mới trong bài học thì lưu lại đây để ôn.")
                            else EmptyView("Không có từ khớp từ khóa")
                        }
                    }
                    items(visible, key = { it.id }) { word ->
                        WordCard(word, hidden = hideMeanings && word.id !in revealed, onReveal = { onReveal(word.id) }, onEdit = { onEdit(word) }, onDelete = { onDelete(word) })
                    }
                    if (state.error != null) {
                        item { Text(state.error, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
                    }
                }
            }
            ExtendedFloatingActionButton(
                onClick = onAdd,
                icon = { Icon(Icons.Filled.Add, contentDescription = null) },
                text = { Text("Thêm từ") },
                modifier = Modifier.align(Alignment.BottomEnd).padding(16.dp),
            )
        }
    }
}

@Composable
private fun WordCard(word: Vocabulary, hidden: Boolean, onReveal: () -> Unit, onEdit: () -> Unit, onDelete: () -> Unit) {
    OutlinedCard(Modifier.fillMaxWidth()) {
        Row(Modifier.padding(start = 16.dp, top = 8.dp, end = 4.dp, bottom = 12.dp), verticalAlignment = Alignment.Top) {
            Column(Modifier.weight(1f).padding(top = 6.dp)) {
                Text(word.word, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(6.dp))
                if (hidden) {
                    Surface(color = MaterialTheme.colorScheme.surfaceVariant, shape = RoundedCornerShape(8.dp), modifier = Modifier.fillMaxWidth().clickable(onClick = onReveal)) {
                        Text("Bấm để xem nghĩa", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp))
                    }
                } else {
                    Text(word.meaning, style = MaterialTheme.typography.bodyLarge)
                }
                word.example?.let {
                    Spacer(Modifier.height(4.dp))
                    Text(it, style = MaterialTheme.typography.bodySmall, fontStyle = FontStyle.Italic, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            Spacer(Modifier.width(4.dp))
            IconButton(onClick = onEdit) { Icon(Icons.Filled.Edit, contentDescription = "Sửa từ ${word.word}") }
            IconButton(onClick = onDelete) { Icon(Icons.Filled.Delete, contentDescription = "Xóa từ ${word.word}") }
        }
    }
}

@Composable
private fun WordDialog(initial: Vocabulary?, saving: Boolean, error: String?, onSave: (String, String, String) -> Unit, onDismiss: () -> Unit) {
    var word by rememberSaveable { mutableStateOf(initial?.word.orEmpty()) }
    var meaning by rememberSaveable { mutableStateOf(initial?.meaning.orEmpty()) }
    var example by rememberSaveable { mutableStateOf(initial?.example.orEmpty()) }
    AlertDialog(
        onDismissRequest = { if (!saving) onDismiss() },
        title = { Text(if (initial == null) "Thêm từ mới" else "Sửa từ") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (initial == null) Text("Ngày nào lưu từ mới cũng được tính vào chuỗi ngày học.", style = MaterialTheme.typography.bodySmall)
                OutlinedTextField(value = word, onValueChange = { word = it.take(100) }, label = { Text("Từ") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                OutlinedTextField(value = meaning, onValueChange = { meaning = it.take(500) }, label = { Text("Nghĩa") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                OutlinedTextField(value = example, onValueChange = { example = it.take(1000) }, label = { Text("Ví dụ (không bắt buộc)") }, modifier = Modifier.fillMaxWidth())
                if (error != null) Text(error, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
            }
        },
        confirmButton = { TextButton(onClick = { onSave(word, meaning, example) }, enabled = !saving) { Text(if (saving) "Đang lưu…" else if (initial == null) "Lưu từ" else "Lưu thay đổi") } },
        dismissButton = { TextButton(onClick = onDismiss, enabled = !saving) { Text("Huỷ") } },
    )
}
