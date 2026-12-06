package com.neurallinkgame.app.ui

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.neurallinkgame.app.NlgViewModel

private enum class Tab(val label: String, val glyph: String) {
    Phases("Fases", "▦"), Experiments("Experimentos", "⟳"), Lab("Laboratório", "∿"), Data("Dados", "⇅"),
}

@Composable
fun NlgApp(
    viewModel: NlgViewModel,
    onBackgroundRun: (String) -> Unit,
    onBackgroundStop: () -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    // Sobrevivem a rotação e a recriação da Activity.
    var tab by rememberSaveable { mutableStateOf(Tab.Phases) }
    var labSelection by rememberSaveable { mutableStateOf<String?>(null) }
    val snackbar = remember { SnackbarHostState() }
    val importBundle = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument(),
    ) { uri -> uri?.let(viewModel::importBundle) }
    val exportBundle = rememberLauncherForActivityResult(
        ActivityResultContracts.CreateDocument("application/octet-stream"),
    ) { uri -> uri?.let(viewModel::exportBundle) }
    LaunchedEffect(state.message) {
        state.message?.let {
            snackbar.showSnackbar(it)
            viewModel.dismissMessage()
        }
    }
    NlgTheme {
        Scaffold(
            containerColor = MaterialTheme.colorScheme.background,
            snackbarHost = { SnackbarHost(snackbar) },
            bottomBar = {
                // Durante a edição da grade a barra some para dar espaço ao mapa; "Sair" volta às abas.
                if (state.draft == null && state.live == null) NavigationBar {
                    Tab.values().forEach { item ->
                        NavigationBarItem(
                            selected = tab == item, onClick = { tab = item },
                            icon = {
                                val running = item == Tab.Experiments && state.busy.isNotEmpty()
                                if (running) {
                                    BadgedBox(badge = { Badge { Text(state.busy.size.toString()) } }) {
                                        Text(item.glyph, modifier = Modifier.clearAndSetSemantics { })
                                    }
                                } else {
                                    Text(item.glyph, modifier = Modifier.clearAndSetSemantics { })
                                }
                            },
                            label = { Text(item.label) },
                        )
                    }
                }
            },
        ) { padding ->
            Box(Modifier.padding(padding)) {
                when (tab) {
                    Tab.Phases -> when {
                        state.draft != null && state.phaseTest != null -> PhaseTestScreen(
                            ui = state.phaseTest!!,
                            playing = state.phaseTestPlaying,
                            loading = state.phaseTestLoading,
                            onBack = { viewModel.stopPhaseTest() },
                            onTogglePlay = { viewModel.togglePhaseTestPlay() },
                            onStep = { viewModel.stepPhaseTest() },
                            onRestart = { viewModel.restartPhaseTest() },
                            onMove = { dx, dy -> viewModel.movePhaseTest(dx, dy) },
                            onInspect = { entityId -> viewModel.inspectPhaseTest(entityId) },
                        )
                        state.draft != null -> PhaseEditorScreen(
                            draft = state.draft!!, canUndo = state.draftHistory.canUndo,
                            canRedo = state.draftHistory.canRedo, saving = state.savingDraft,
                            catalog = state.elementCatalog, catalogLoading = state.elementCatalogLoading,
                            prefabs = state.prefabs, prefabsLoading = state.prefabsLoading,
                            pendingPrefabBlocks = state.pendingPrefabBlocks,
                            testing = state.phaseTestLoading,
                            onStartTest = { state.draft?.let { viewModel.startPhaseTest(it) } },
                            onRefreshPrefabs = { viewModel.refreshPrefabs() },
                            onSavePrefab = { name, indices -> viewModel.savePrefab(name, indices) },
                            onInsertPrefab = { prefabId -> viewModel.preparePrefabInsert(prefabId) },
                            onPrefabPlaced = viewModel::prefabPlaced,
                            onDeletePrefab = { prefabId -> viewModel.deletePrefab(prefabId) },
                            onEdit = viewModel::editDraft, onNotify = viewModel::notify,
                            onUndo = viewModel::undoDraft, onRedo = viewModel::redoDraft,
                            onSave = viewModel::saveDraft, onExit = viewModel::discardDraft,
                        )
                        state.settingUp -> PhaseSetupScreen(onStart = viewModel::startDraft, onCancel = viewModel::cancelSetup)
                        else -> PhasesScreen(
                            phases = state.phases, loading = state.phasesLoading, opening = state.openingPhase,
                            preview = state.preview, issues = state.previewIssues,
                            onOpen = viewModel::openPhase, onClose = viewModel::closePhase, onRefresh = viewModel::refreshPhases,
                            onNew = viewModel::openSetup, onEdit = viewModel::editPhase,
                        )
                    }
                    Tab.Experiments -> {
                        val live = state.live
                        if (live != null) LiveScreen(
                            ui = live, onBack = viewModel::closeLive, onTogglePlay = viewModel::togglePlay,
                            onStep = viewModel::stepOnce, onSpeed = viewModel::setSpeed,
                            onToggleAll = viewModel::toggleShowAll, onToggleExplored = viewModel::toggleShowExplored,
                            onDiscard = viewModel::discardLiveGeneration,
                            onToggleAuto = viewModel::toggleAuto,
                        ) else ExperimentsScreen(
                            experiments = state.experiments, states = state.states, busy = state.busy, phases = state.phases,
                            backgroundExperimentId = state.backgroundExperimentId,
                            onCreate = viewModel::create, onRun = viewModel::runGeneration, onResume = viewModel::resume,
                            onFinish = viewModel::finish, onDelete = viewModel::deleteExperiment,
                            onRefresh = viewModel::refreshExperiments,
                            onOpenLab = { labSelection = it; tab = Tab.Lab }, onLive = viewModel::openLive,
                            onBackgroundRun = onBackgroundRun, onBackgroundStop = onBackgroundStop,
                        )
                    }
                    Tab.Data -> DataScreen(
                        onImport = { importBundle.launch(arrayOf("*/*")) },
                        onExport = { exportBundle.launch("neural-link-game.nlgbundle") },
                    )
                    Tab.Lab -> LabScreen(
                        experiments = state.experiments, selected = labSelection,
                        history = labSelection?.let { state.histories[it] },
                        learning = labSelection?.let { state.learning[it] },
                        provenance = labSelection?.let { state.provenance[it] },
                        weightChanges = labSelection?.let { state.weightChanges[it] },
                        members = labSelection?.let { state.members[it] },
                        inspection = labSelection?.let { state.inspection[it] },
                        onInspect = { generation, memberId ->
                            labSelection?.let { id -> viewModel.inspectMember(id, generation, memberId) }
                        },
                        onReplay = { labSelection?.let { id -> viewModel.replayMember(id) } },
                        comparison = state.comparison, comparing = state.comparing,
                        onCompare = viewModel::compareExperiments,
                        onSelect = { labSelection = it },
                        onLoad = { viewModel.loadHistory(it); viewModel.loadLearning(it); viewModel.loadObservability(it) },
                    )
                }
            }
        }
    }
}
