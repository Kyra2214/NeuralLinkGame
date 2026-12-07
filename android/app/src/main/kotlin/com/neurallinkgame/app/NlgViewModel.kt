package com.neurallinkgame.app

import android.net.Uri
import androidx.lifecycle.ViewModel
import com.neurallinkgame.app.editor.EditorDraft
import com.neurallinkgame.app.editor.DraftHistory
import com.neurallinkgame.app.editor.GridBlock
import org.json.JSONObject
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class UiState(
    val elementCatalog: List<ElementDefinitionInfo> = emptyList(),
    val elementCatalogLoading: Boolean = false,
    val phases: List<PhaseEntry> = emptyList(),
    val phasesLoading: Boolean = false,
    val openingPhase: String? = null,
    /** Menu de nova fase aberto (escolha do tamanho da grade). */
    val settingUp: Boolean = false,
    /** Rascunho em edição na grade; `null` fora do editor. */
    val draft: EditorDraft? = null,
    val draftHistory: DraftHistory = DraftHistory(),
    val savingDraft: Boolean = false,
    val prefabs: List<PrefabSummary> = emptyList(),
    val prefabsLoading: Boolean = false,
    val pendingPrefabBlocks: List<GridBlock>? = null,
    val phaseTest: PhaseTestUi? = null,
    val phaseTestPlaying: Boolean = false,
    val phaseTestLoading: Boolean = false,
    val preview: PhasePreview? = null,
    val previewIssues: List<PhaseIssue> = emptyList(),
    val experiments: List<ExperimentSummary> = emptyList(),
    val states: Map<String, ExperimentState> = emptyMap(),
    val histories: Map<String, History> = emptyMap(),
    val learning: Map<String, LearningReport> = emptyMap(),
    val provenance: Map<String, ExperimentProvenance> = emptyMap(),
    val members: Map<String, GenerationMembers> = emptyMap(),
    val inspection: Map<String, MemberInspection> = emptyMap(),
    val weightChanges: Map<String, List<WeightChangeRow>> = emptyMap(),
    /** Última comparação pedida no laboratório; `null` antes do primeiro pedido. */
    val comparison: ExperimentComparison? = null,
    val comparing: Boolean = false,
    val busy: Set<String> = emptySet(),
    val backgroundExperimentId: String? = null,
    /** Tela ao vivo aberta (mapa + chat dos agentes); `null` quando fechada. */
    val live: LiveUi? = null,
    val message: String? = null,
)

class NlgViewModel(private val repository: NlgRepository) : ViewModel() {
    private val _state = MutableStateFlow(UiState())
    val state: StateFlow<UiState> = _state.asStateFlow()
    private var phaseTestJob: Job? = null

    init {
        refreshElementCatalog()
        refreshPhases()
        refreshExperiments()
        refreshPrefabs()
    }

    fun refreshElementCatalog(category: String? = null) = viewModelScope.launch {
        _state.update { it.copy(elementCatalogLoading = true) }
        repository.elementCatalog(category)
            .onSuccess { elements -> _state.update { it.copy(elementCatalog = elements) } }
            .onFailure(::fail)
        _state.update { it.copy(elementCatalogLoading = false) }
    }

    fun notify(text: String) = _state.update { it.copy(message = text) }

    fun setBackgroundExperiment(id: String?, running: Boolean) {
        _state.update {
            it.copy(backgroundExperimentId = if (running) id else if (it.backgroundExperimentId == id) null else it.backgroundExperimentId)
        }
        if (id != null) viewModelScope.launch {
            repository.status(id)
                .onSuccess { status -> _state.update { it.copy(states = it.states + (id to status)) } }
                .onFailure(::fail)
        }
    }

    fun dismissMessage() = _state.update { it.copy(message = null) }

    private fun fail(error: Throwable) = _state.update { it.copy(message = error.message ?: "Erro desconhecido.") }

    fun refreshPrefabs() = viewModelScope.launch {
        _state.update { it.copy(prefabsLoading = true) }
        repository.prefabs()
            .onSuccess { prefabs -> _state.update { it.copy(prefabs = prefabs) } }
            .onFailure(::fail)
        _state.update { it.copy(prefabsLoading = false) }
    }

    fun savePrefab(name: String, indices: Set<Int>) = viewModelScope.launch {
        val draft = _state.value.draft ?: return@launch
        repository.savePrefab(name, draft, indices)
            .onSuccess { prefab ->
                notify("Modelo “${prefab.name}” salvo com ${prefab.blockCount} blocos.")
                refreshPrefabs()
            }
            .onFailure(::fail)
    }

    fun preparePrefabInsert(prefabId: String) = viewModelScope.launch {
        repository.prefab(prefabId)
            .onSuccess { prefab ->
                val cols = prefab.getInt("cols")
                val rows = prefab.getInt("rows")
                val params = JSONObject()
                    .put("name", prefab.getString("name"))
                    .put("cols", cols)
                    .put("rows", rows)
                    .put("active_layer_id", "default")
                    .put("start", JSONObject().put("col", 0).put("row", 0))
                    .put("goal", JSONObject().put("col", cols - 1).put("row", rows - 1))
                    .put("layers", prefab.getJSONArray("layers"))
                    .put("blocks", prefab.getJSONArray("blocks"))
                val prefabDraft = EditorDraft.fromParams(params)
                _state.update {
                    it.copy(
                        pendingPrefabBlocks = prefabDraft.blocks,
                        message = "Modelo carregado. Toque na grade para escolher o ponto de inserção.",
                    )
                }
            }
            .onFailure(::fail)
    }

    fun prefabPlaced() = _state.update { it.copy(pendingPrefabBlocks = null) }

    fun deletePrefab(prefabId: String) = viewModelScope.launch {
        repository.deletePrefab(prefabId)
            .onSuccess {
                notify("Modelo removido.")
                refreshPrefabs()
            }
            .onFailure(::fail)
    }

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

    fun editPhase(phaseId: String) = viewModelScope.launch {
        if (_state.value.openingPhase != null || _state.value.draft != null) return@launch
        _state.update { it.copy(openingPhase = phaseId) }
        repository.phaseDraft(phaseId)
            .onSuccess { draft ->
                _state.update {
                    it.copy(
                        draft = draft,
                        draftHistory = DraftHistory(),
                        preview = null,
                        previewIssues = emptyList(),
                    )
                }
            }
            .onFailure(::fail)
        _state.update { it.copy(openingPhase = null) }
    }

    fun openSetup() = _state.update { it.copy(settingUp = true) }

    fun cancelSetup() = _state.update { it.copy(settingUp = false) }

    fun startDraft(name: String, cols: Int, rows: Int) = _state.update {
        it.copy(settingUp = false, draft = EditorDraft(name.trim(), cols, rows), draftHistory = DraftHistory())
    }

    /** Aplica uma edição; devolve a mensagem de recusa (ou `null`). Guarda o estado anterior para desfazer. */
    fun editDraft(edit: (EditorDraft) -> com.neurallinkgame.app.editor.EditResult): String? {
        val current = _state.value.draft ?: return null
        val result = edit(current)
        if (result.draft != current) {
            _state.update { it.copy(draft = result.draft, draftHistory = it.draftHistory.record(current)) }
        }
        return result.error
    }

    fun undoDraft() = _state.update {
        val current = it.draft ?: return@update it
        val step = it.draftHistory.undo(current) ?: return@update it
        it.copy(draft = step.draft, draftHistory = step.history)
    }

    fun redoDraft() = _state.update {
        val current = it.draft ?: return@update it
        val step = it.draftHistory.redo(current) ?: return@update it
        it.copy(draft = step.draft, draftHistory = step.history)
    }

    fun discardDraft() {
        if (_state.value.phaseTest != null) stopPhaseTest()
        _state.update {
            it.copy(draft = null, draftHistory = DraftHistory(), pendingPrefabBlocks = null)
        }
    }

    fun startPhaseTest(draft: EditorDraft) = viewModelScope.launch {
        if (!draft.isReady) {
            notify("Defina os pontos A e B antes de testar a fase.")
            return@launch
        }
        phaseTestJob?.cancel()
        _state.update { it.copy(phaseTestLoading = true, phaseTest = null, phaseTestPlaying = false) }
        repository.startPhaseTest(draft)
            .onSuccess { test ->
                _state.update { it.copy(phaseTest = test, phaseTestLoading = false) }
            }
            .onFailure {
                fail(it)
                _state.update { current -> current.copy(phaseTestLoading = false) }
            }
    }

    fun movePhaseTest(dx: Double, dy: Double) = viewModelScope.launch {
        val test = _state.value.phaseTest ?: return@launch
        if (_state.value.phaseTestPlaying || _state.value.phaseTestLoading) return@launch
        _state.update { it.copy(phaseTestLoading = true) }
        repository.movePhaseTest(test.sessionId, dx, dy)
            .onSuccess { result -> _state.update { it.copy(phaseTest = result) } }
            .onFailure(::fail)
        _state.update { it.copy(phaseTestLoading = false) }
    }

    fun stepPhaseTest() = viewModelScope.launch {
        val test = _state.value.phaseTest ?: return@launch
        if (_state.value.phaseTestPlaying || _state.value.phaseTestLoading) return@launch
        _state.update { it.copy(phaseTestLoading = true) }
        repository.stepPhaseTest(test.sessionId, 1)
            .onSuccess { result -> _state.update { it.copy(phaseTest = result) } }
            .onFailure(::fail)
        _state.update { it.copy(phaseTestLoading = false) }
    }

    fun togglePhaseTestPlay() {
        val current = _state.value
        if (current.phaseTest == null) return
        if (current.phaseTestPlaying) {
            phaseTestJob?.cancel()
            _state.update { it.copy(phaseTestPlaying = false) }
            return
        }
        val sessionId = current.phaseTest.sessionId
        _state.update { it.copy(phaseTestPlaying = true) }
        phaseTestJob = viewModelScope.launch {
            while (isActive) {
                val test = _state.value.phaseTest ?: break
                if (!test.phaseState.equals("running", ignoreCase = true)) break
                val result = repository.stepPhaseTest(sessionId, 1)
                if (result.isFailure) {
                    result.exceptionOrNull()?.let(::fail)
                    break
                }
                val updated = result.getOrThrow()
                _state.update { it.copy(phaseTest = updated) }
                if (!updated.phaseState.equals("running", ignoreCase = true)) break
                delay(100)
            }
            _state.update { it.copy(phaseTestPlaying = false) }
        }
    }

    fun restartPhaseTest() = viewModelScope.launch {
        val test = _state.value.phaseTest ?: return@launch
        phaseTestJob?.cancel()
        _state.update { it.copy(phaseTestPlaying = false, phaseTestLoading = true) }
        repository.restartPhaseTest(test.sessionId)
            .onSuccess { result -> _state.update { it.copy(phaseTest = result) } }
            .onFailure(::fail)
        _state.update { it.copy(phaseTestLoading = false) }
    }

    fun inspectPhaseTest(entityId: String) = viewModelScope.launch {
        val test = _state.value.phaseTest ?: return@launch
        repository.inspectPhaseTest(test.sessionId, entityId)
            .onSuccess { result -> _state.update { it.copy(phaseTest = result) } }
            .onFailure(::fail)
    }

    fun stopPhaseTest() = viewModelScope.launch {
        val test = _state.value.phaseTest ?: return@launch
        phaseTestJob?.cancel()
        repository.stopPhaseTest(test.sessionId).onFailure(::fail)
        _state.update {
            it.copy(phaseTest = null, phaseTestPlaying = false, phaseTestLoading = false)
        }
    }

    fun saveDraft() = viewModelScope.launch {
        val draft = _state.value.draft ?: return@launch
        if (!draft.isReady || _state.value.savingDraft) return@launch
        _state.update { it.copy(savingDraft = true) }
        repository.createGridPhase(draft)
            .onSuccess { saved ->
                val warning = if (saved.reachable) "" else " Atenção: não há caminho livre entre A e B."
                _state.update {
                    it.copy(
                        draft = null,
                        draftHistory = DraftHistory(),
                        pendingPrefabBlocks = null,
                        message = if (draft.phaseId != null) {
                            "Fase “${draft.name}” atualizada (${saved.phaseId}).$warning"
                        } else {
                            "Fase “${draft.name}” salva (${saved.phaseId}).$warning"
                        },
                    )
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

    fun loadLearning(id: String) = viewModelScope.launch {
        repository.learning(id).onSuccess { report -> _state.update { it.copy(learning = it.learning + (id to report)) } }
            .onFailure(::fail)
    }

    fun loadObservability(id: String) = viewModelScope.launch {
        repository.members(id).onSuccess { value -> _state.update { it.copy(members = it.members + (id to value)) } }
            .onFailure(::fail)
        repository.provenance(id).onSuccess { value -> _state.update { it.copy(provenance = it.provenance + (id to value)) } }
            .onFailure(::fail)
        repository.weightChanges(id).onSuccess { rows -> _state.update { it.copy(weightChanges = it.weightChanges + (id to rows)) } }
            .onFailure(::fail)
    }

    /** Compara 2 ou mais experimentos; falha do núcleo vira mensagem, sem apagar a comparação anterior. */
    fun compareExperiments(ids: List<String>) = viewModelScope.launch {
        if (ids.size < 2) return@launch
        _state.update { it.copy(comparing = true) }
        repository.compare(ids)
            .onSuccess { value -> _state.update { it.copy(comparison = value, comparing = false) } }
            .onFailure { _state.update { current -> current.copy(comparing = false) }; fail(it) }
    }

    /** Carrega atividade neural, observações e a especificação de replay de um indivíduo gravado. */
    fun inspectMember(id: String, generation: Int, memberId: String) = viewModelScope.launch {
        _state.update { it.copy(inspection = it.inspection + (id to MemberInspection(generation, memberId, loading = true))) }
        val activity = repository.neuralActivity(id, generation, memberId)
        val observations = repository.observations(id, generation, memberId)
        val spec = repository.replaySpec(id, generation, memberId)
        val trajectory = repository.trajectory(id, generation, memberId)
        val error = listOf(activity, observations, spec, trajectory).firstNotNullOfOrNull { it.exceptionOrNull() }?.message
        _state.update {
            it.copy(inspection = it.inspection + (id to MemberInspection(
                generation, memberId, activity = activity.getOrNull(), observations = observations.getOrNull(),
                spec = spec.getOrNull(), error = error, trajectory = trajectory.getOrNull(),
            )))
        }
    }

    /** Reexecuta o episódio do indivíduo inspecionado; falhas (fase alterada, registro incompleto) viram texto. */
    fun replayMember(id: String) = viewModelScope.launch {
        val current = _state.value.inspection[id] ?: return@launch
        val outcome = repository.replay(id, current.generation, current.memberId)
        _state.update {
            it.copy(inspection = it.inspection + (id to current.copy(
                replay = outcome.getOrNull(), replayError = outcome.exceptionOrNull()?.message,
            )))
        }
    }

    private fun launchBusy(id: String, block: suspend () -> Unit) = viewModelScope.launch {
        if (id in _state.value.busy) return@launch
        _state.update { it.copy(busy = it.busy + id) }
        try { block() } finally { _state.update { it.copy(busy = it.busy - id) } }
    }

    fun create(
        id: String, phaseId: String, name: String, populationSize: Int, seed: Int, maxSteps: Int,
        chatDecision: Boolean, lifeMaxSteps: Int, lifeMinimumScore: Int, resourceProfile: String,
        durationMode: String = "global_steps", durationLimit: Int? = 10000, completionTarget: Int? = null,
    ) =
        launchBusy(id) {
            repository.create(
                id, phaseId, name.ifBlank { id }, populationSize, seed, maxSteps, chatDecision,
                lifeMaxSteps, lifeMinimumScore, resourceProfile, durationMode, durationLimit, completionTarget,
            )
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

    fun deleteExperiment(id: String) = launchBusy(id) {
        repository.deleteExperiment(id).onSuccess {
            _state.update { current -> current.copy(
                experiments = current.experiments.filterNot { it.id == id },
                states = current.states - id, histories = current.histories - id,
                learning = current.learning - id, provenance = current.provenance - id,
                weightChanges = current.weightChanges - id, members = current.members - id,
                inspection = current.inspection - id,
                comparison = current.comparison?.takeUnless { c -> c.experiments.any { it.experimentId == id } },
                message = "Experimento $id excluído.",
            ) }
        }.onFailure(::fail)
    }

    /** Importa um pacote validado sem sobrescrever fases ou experimentos existentes. */
    fun importBundle(source: Uri) = viewModelScope.launch {
        repository.importBundle(source)
            .onSuccess { response ->
                val count = response.optJSONObject("result")?.optJSONArray("imported")?.length() ?: 0
                notify("Pacote importado. $count arquivo(s) adicionados.")
                refreshPhases()
                refreshExperiments()
            }
            .onFailure(::fail)
    }

    /** Exporta os dados do projeto para o destino escolhido pelo usuário. */
    fun exportBundle(destination: Uri) = viewModelScope.launch {
        repository.exportBundle(destination)
            .onSuccess { response ->
                val size = response.optJSONObject("result")?.optLong("size_bytes") ?: 0L
                notify("Pacote exportado com sucesso (" + (size / 1024) + " KB).")
            }
            .onFailure(::fail)
    }

    // ------------------------------------------------------------------ ao vivo
    private var liveJob: Job? = null
    private var chatCounter = 0L

    /** Abre a tela ao vivo do experimento (ativo) e começa a rodar rodada a rodada. */
    fun openLive(id: String) {
        if (_state.value.live != null) return
        val state = _state.value.states[id]
        val phaseId = state?.phaseId
        if (state == null || phaseId == null || !state.active) {
            notify("Retome o experimento antes de iniciar.")
            return
        }
        val name = _state.value.experiments.firstOrNull { it.id == id }?.name ?: id
        _state.update { it.copy(live = LiveUi(experimentId = id, name = name)) }
        viewModelScope.launch {
            val preview = repository.phasePreview(phaseId).getOrElse { error ->
                fail(error); _state.update { it.copy(live = null) }; return@launch
            }
            val world = LiveWorld(preview)
            _state.update { it.copy(live = it.live?.copy(world = world, loading = false)) }
            // Se já havia uma geração em andamento, retoma o desenho de onde parou.
            repository.liveFrame(id).onSuccess { frame -> if (frame.live) applyFrame(frame) }.onFailure(::fail)
            setPlaying(true)
        }
    }

    /** Fecha a tela; a geração em andamento continua guardada no núcleo e pode ser retomada. */
    fun closeLive() {
        liveJob?.cancel()
        _state.update { it.copy(live = null) }
        refreshExperiments()
    }

    fun togglePlay() {
        val live = _state.value.live ?: return
        setPlaying(!live.playing)
    }

    fun setSpeed(speed: LiveSpeed) = _state.update { it.copy(live = it.live?.copy(speed = speed)) }

    fun toggleAuto() = _state.update { it.copy(live = it.live?.let { live -> live.copy(auto = !live.auto) }) }

    fun toggleShowAll() = _state.update { it.copy(live = it.live?.let { live -> live.copy(showAll = !live.showAll, version = live.version + 1) }) }

    fun toggleShowExplored() = _state.update { it.copy(live = it.live?.let { live -> live.copy(showExplored = !live.showExplored, version = live.version + 1) }) }

    /** Avança exatamente uma rodada (com a animação pausada). */
    fun stepOnce() {
        val live = _state.value.live ?: return
        if (live.playing || live.loading || live.world == null) return
        viewModelScope.launch { doStep(live.experimentId, 1) }
    }

    /** Descarta a geração em andamento e volta ao começo dela. */
    fun discardLiveGeneration() {
        val live = _state.value.live ?: return
        liveJob?.cancel()
        viewModelScope.launch {
            repository.liveAbort(live.experimentId).onFailure(::fail)
            live.world?.reset()
            _state.update { current ->
                current.copy(live = current.live?.let { l ->
                    l.copy(
                        playing = false, loading = false, members = emptyList(), tick = 0,
                        totals = LiveTotals(0, 0, 0), finishedCycle = null, version = l.version + 1,
                    )
                })
            }
            loadStatus(live.experimentId)
            notify("Geração descartada; toque em ▶ para recomeçar.")
        }
    }

    private fun setPlaying(playing: Boolean) {
        _state.update { current ->
            current.copy(live = current.live?.let { l ->
                l.copy(playing = playing, finishedCycle = if (playing) null else l.finishedCycle)
            })
        }
        // Pausar não cancela: uma chamada em andamento precisa terminar e ter o quadro aplicado,
        // senão o trecho andado pelos indivíduos some do desenho. O laço sai sozinho.
        if (playing) startLoop()
    }

    private fun startLoop() {
        val previous = liveJob
        liveJob = viewModelScope.launch {
            previous?.join()
            while (isActive) {
                val live = _state.value.live ?: break
                if (!live.playing || live.world == null) break
                if (!doStep(live.experimentId, live.speed.ticks)) break
                val after = _state.value.live ?: break
                if (!after.playing) break
                if (after.finishedCycle != null) {
                    if (!after.auto) { setPlaying(false); break }
                    delay(AUTO_PAUSE_MS) // deixa ver o resultado antes da próxima geração
                } else {
                    delay(after.speed.delayMs)
                }
            }
        }
    }

    /** Pede `ticks` rodadas ao núcleo e aplica o quadro; em erro, pausa e avisa. */
    private suspend fun doStep(id: String, ticks: Int): Boolean {
        _state.update { it.copy(live = it.live?.copy(loading = true)) }
        val result = repository.liveStep(id, ticks)
        result.onSuccess { applyFrame(it) }.onFailure { error ->
            fail(error)
            _state.update { it.copy(live = it.live?.copy(playing = false)) }
        }
        _state.update { it.copy(live = it.live?.copy(loading = false)) }
        return result.isSuccess
    }

    private fun applyFrame(frame: LiveFrame) {
        _state.update { current ->
            val live = current.live ?: return@update current
            val world = live.world ?: return@update current
            if (frame.started) world.reset()
            world.apply(frame)
            val entries = frame.chat.map { ChatEntry(++chatCounter, it) }
            val chat = (if (frame.full) entries else live.chat + entries).takeLast(CHAT_LIMIT)
            val finished = if (frame.finished) frame.cycle else null
            current.copy(
                states = frame.status?.let { current.states + (live.experimentId to it) } ?: current.states,
                live = live.copy(
                    version = live.version + 1, members = frame.members, generation = frame.generation,
                    tick = frame.tick, totals = frame.totals, chat = chat,
                    // Em modo automático segue tocando; senão para ao fim da geração.
                    playing = live.playing && (!frame.finished || live.auto), finishedCycle = finished,
                ),
            )
        }
        if (frame.finished) _state.value.live?.experimentId?.let { loadHistory(it) }
    }

    private companion object {
        const val CHAT_LIMIT = 300
        const val AUTO_PAUSE_MS = 1500L
    }

    class Factory(private val repository: NlgRepository) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T = NlgViewModel(repository) as T
    }
}
