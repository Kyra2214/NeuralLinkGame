package com.neurallinkgame.app

import androidx.lifecycle.ViewModel
import com.neurallinkgame.app.editor.EditorDraft
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class UiState(
    val phases: List<PhaseEntry> = emptyList(),
    val phasesLoading: Boolean = false,
    val openingPhase: String? = null,
    /** Menu de nova fase aberto (escolha do tamanho da grade). */
    val settingUp: Boolean = false,
    /** Rascunho em edição na grade; `null` fora do editor. */
    val draft: EditorDraft? = null,
    val draftHistory: List<EditorDraft> = emptyList(),
    val savingDraft: Boolean = false,
    val preview: PhasePreview? = null,
    val previewIssues: List<PhaseIssue> = emptyList(),
    val experiments: List<ExperimentSummary> = emptyList(),
    val states: Map<String, ExperimentState> = emptyMap(),
    val histories: Map<String, History> = emptyMap(),
    val busy: Set<String> = emptySet(),
    val message: String? = null,
)

class NlgViewModel(private val repository: NlgRepository) : ViewModel() {
    private val _state = MutableStateFlow(UiState())
    val state: StateFlow<UiState> = _state.asStateFlow()

    init {
        refreshPhases()
        refreshExperiments()
    }

    fun notify(text: String) = _state.update { it.copy(message = text) }

    fun dismissMessage() = _state.update { it.copy(message = null) }

    private fun fail(error: Throwable) = _state.update { it.copy(message = error.message ?: "Erro desconhecido.") }

    fun refreshPhases() = viewModelScope.launch {
        _state.update { it.copy(phasesLoading = true) }
        repository.gallery()
            .onSuccess { phases -> _state.update { it.copy(phases = phases) } }
            .onFailure(::fail)
        _state.update { it.copy(phasesLoading = false) }
    }

    fun openPhase(phaseId: String) = viewModelScope.launch {
        if (_state.value.openingPhase != null) return@launch
        _state.update { it.copy(openingPhase = phaseId, preview = null, previewIssues = emptyList()) }
        // As validações chegam antes da tela de detalhe, para ela já abrir completa.
        val issues = repository.phaseIssues(phaseId).getOrDefault(emptyList())
        repository.phasePreview(phaseId)
            .onSuccess { preview -> _state.update { it.copy(preview = preview, previewIssues = issues) } }
            .onFailure(::fail)
        _state.update { it.copy(openingPhase = null) }
    }

    fun openSetup() = _state.update { it.copy(settingUp = true) }

    fun cancelSetup() = _state.update { it.copy(settingUp = false) }

    fun startDraft(name: String, cols: Int, rows: Int) = _state.update {
        it.copy(settingUp = false, draft = EditorDraft(name.trim(), cols, rows), draftHistory = emptyList())
    }

    /** Aplica uma edição; devolve a mensagem de recusa (ou `null`). Guarda o estado anterior para desfazer. */
    fun editDraft(edit: (EditorDraft) -> com.neurallinkgame.app.editor.EditResult): String? {
        val current = _state.value.draft ?: return null
        val result = edit(current)
        if (result.draft != current) {
            _state.update { it.copy(draft = result.draft, draftHistory = (it.draftHistory + current).takeLast(HISTORY_LIMIT)) }
        }
        return result.error
    }

    fun undoDraft() = _state.update {
        val previous = it.draftHistory.lastOrNull() ?: return@update it
        it.copy(draft = previous, draftHistory = it.draftHistory.dropLast(1))
    }

    fun discardDraft() = _state.update { it.copy(draft = null, draftHistory = emptyList()) }

    fun saveDraft() = viewModelScope.launch {
        val draft = _state.value.draft ?: return@launch
        if (!draft.isReady || _state.value.savingDraft) return@launch
        _state.update { it.copy(savingDraft = true) }
        repository.createGridPhase(draft)
            .onSuccess { saved ->
                val warning = if (saved.reachable) "" else " Atenção: não há caminho livre entre A e B."
                _state.update {
                    it.copy(draft = null, draftHistory = emptyList(), message = "Fase “${draft.name}” salva (${saved.phaseId}).$warning")
                }
                refreshPhases()
            }
            .onFailure(::fail)
        _state.update { it.copy(savingDraft = false) }
    }

    fun closePhase() = _state.update { it.copy(preview = null, previewIssues = emptyList()) }

    fun refreshExperiments() = viewModelScope.launch {
        repository.experiments().onSuccess { list ->
            _state.update { it.copy(experiments = list) }
            list.forEach { summary -> loadStatus(summary.id) }
        }.onFailure(::fail)
    }

    private suspend fun loadStatus(id: String) {
        repository.status(id).onSuccess { status -> _state.update { it.copy(states = it.states + (id to status)) } }
    }

    fun loadHistory(id: String) = viewModelScope.launch {
        repository.history(id).onSuccess { history -> _state.update { it.copy(histories = it.histories + (id to history)) } }
            .onFailure(::fail)
    }

    private fun launchBusy(id: String, block: suspend () -> Unit) = viewModelScope.launch {
        if (id in _state.value.busy) return@launch
        _state.update { it.copy(busy = it.busy + id) }
        try { block() } finally { _state.update { it.copy(busy = it.busy - id) } }
    }

    fun create(id: String, phaseId: String, name: String, populationSize: Int, seed: Int, maxSteps: Int) =
        launchBusy(id) {
            repository.create(id, phaseId, name.ifBlank { id }, populationSize, seed, maxSteps)
                .onSuccess { status -> _state.update { it.copy(states = it.states + (id to status)) } }
                .onFailure(::fail)
            refreshExperiments()
        }

    fun runGeneration(id: String) = launchBusy(id) {
        repository.runGeneration(id)
            .onSuccess { status -> _state.update { it.copy(states = it.states + (id to status)) } }
            .onFailure(::fail)
        loadHistory(id)
    }

    fun resume(id: String) = launchBusy(id) {
        repository.resume(id)
            .onSuccess { status -> _state.update { it.copy(states = it.states + (id to status)) } }
            .onFailure(::fail)
    }

    fun finish(id: String) = launchBusy(id) {
        repository.finish(id).onFailure(::fail)
        refreshExperiments()
    }

    private companion object { const val HISTORY_LIMIT = 100 }

    class Factory(private val repository: NlgRepository) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T = NlgViewModel(repository) as T
    }
}
