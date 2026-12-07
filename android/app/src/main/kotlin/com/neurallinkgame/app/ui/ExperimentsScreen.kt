@file:OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)

package com.neurallinkgame.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.platform.LocalContext
import com.neurallinkgame.app.ExperimentState
import com.neurallinkgame.app.ExperimentSummary
import com.neurallinkgame.app.PhaseEntry
import com.neurallinkgame.app.PopulationInfo
import com.neurallinkgame.app.MobileResourceProfile
import com.neurallinkgame.app.MobileResourceProfiles

private val IdPattern = Regex("[A-Za-z0-9_-]+")

// Valores iniciais dos campos; espelham `IndividualLifePolicy` do núcleo (conferido por teste de paridade).
private const val DEFAULT_LIFE_MAX_STEPS = 1000
private const val DEFAULT_LIFE_MINIMUM_SCORE = -30

@Composable
fun ExperimentsScreen(
    experiments: List<ExperimentSummary>, states: Map<String, ExperimentState>, busy: Set<String>,
    phases: List<PhaseEntry>, backgroundExperimentId: String?,
    onCreate: (id: String, phaseId: String, name: String, size: Int, seed: Int, steps: Int, chatDecision: Boolean,
        lifeMaxSteps: Int, lifeMinimumScore: Int, resourceProfile: String, durationMode: String,
        durationLimit: Int?, completionTarget: Int?) -> Unit,
    onRun: (String) -> Unit, onResume: (String) -> Unit, onFinish: (String) -> Unit,
    onDelete: (String) -> Unit, onRefresh: () -> Unit, onOpenLab: (String) -> Unit, onLive: (String) -> Unit,
    onBackgroundRun: (String) -> Unit, onBackgroundStop: () -> Unit,
) {
    var creating by rememberSaveable { mutableStateOf(false) }
    var finishing by rememberSaveable { mutableStateOf<String?>(null) }
    var deleting by rememberSaveable { mutableStateOf<String?>(null) }
    val hasValidPhase = phases.any { it.valid }
    ScreenContainer {
        LazyColumn(
            Modifier.fillMaxSize(), contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            item {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Text("Experimentos", style = MaterialTheme.typography.headlineSmall)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedButton(onClick = onRefresh) { Text("Atualizar") }
                            Button(onClick = { creating = true }, enabled = hasValidPhase) { Text("Novo") }
                        }
                    }
                    if (!hasValidPhase) {
                        Text(
                            "Para criar um experimento é preciso ao menos uma fase válida.",
                            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
            if (experiments.isEmpty()) {
                item { EmptyState("Nenhum experimento ainda", "Toque em “Novo” para escolher uma fase e iniciar a primeira geração.") }
            }
            items(experiments, key = { it.id }) { summary ->
                ExperimentCard(summary, states[summary.id], summary.id in busy, onRun, onResume, { finishing = it },
                    { deleting = it }, onOpenLab, onLive, onBackgroundRun,
                    backgroundExperimentId == summary.id, onBackgroundStop)
            }
        }
    }
    if (creating) {
        CreateDialog(
            phases = phases.filter { it.valid }, existingIds = experiments.map { it.id }.toSet(),
            onDismiss = { creating = false },
        ) { id, phase, name, size, seed, steps, chatDecision, lifeSteps, lifeFloor, resourceProfile, durationMode, durationLimit, completionTarget ->
            creating = false
            onCreate(id, phase, name, size, seed, steps, chatDecision, lifeSteps, lifeFloor, resourceProfile, durationMode, durationLimit, completionTarget)
        }
    }
    deleting?.let { id ->
        AlertDialog(
            onDismissRequest = { deleting = null },
            title = { Text("Excluir experimento?") },
            text = { Text("O experimento “$id” e somente os dados dele (histórico, episódios, cérebros, checkpoints e memória própria) serão apagados permanentemente. Os outros experimentos não serão alterados. Esta ação não pode ser desfeita.") },
            confirmButton = {
                TextButton(onClick = { deleting = null; onDelete(id) }) { Text("Excluir definitivamente") }
            },
            dismissButton = { TextButton(onClick = { deleting = null }) { Text("Cancelar") } },
        )
    }
    finishing?.let { id ->
        AlertDialog(
            onDismissRequest = { finishing = null },
            title = { Text("Finalizar experimento?") },
            text = { Text("“$id” deixa de estar ativo. A geração em andamento não pode ser cancelada no meio, então finalize entre gerações.") },
            confirmButton = { TextButton(onClick = { finishing = null; onFinish(id) }) { Text("Finalizar") } },
            dismissButton = { TextButton(onClick = { finishing = null }) { Text("Cancelar") } },
        )
    }
}

@Composable
private fun ExperimentCard(
    summary: ExperimentSummary, state: ExperimentState?, busy: Boolean,
    onRun: (String) -> Unit, onResume: (String) -> Unit, onFinish: (String) -> Unit,
    onDelete: (String) -> Unit, onOpenLab: (String) -> Unit, onLive: (String) -> Unit,
    onBackgroundRun: (String) -> Unit, backgroundRunning: Boolean, onBackgroundStop: () -> Unit,
) {
    val active = state?.active == true
    val liveInProgress = state?.live == true
    val cycle = state?.lastCycle
    Card(Modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerHigh)) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text(summary.name, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                if (backgroundRunning) StatusPill("Segundo plano", NlgTheme.colors.info)
                else if (active) StatusPill("Ativo", NlgTheme.colors.success)
                else StatusPill(summary.status.replaceFirstChar { it.uppercase() }, MaterialTheme.colorScheme.outline)
            }
            Text(
                "${summary.id} · geração ${state?.generation ?: summary.latestGeneration}",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            if (state?.chatDecision == true) StatusPill("Chat nas decisões", NlgTheme.colors.info)
            state?.lifePolicy?.let {
                Text(
                    "Vida: até ${it.maxSteps} passos; encerra com pontuação abaixo de ${it.minimumScore}.",
                    style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            state?.duration?.let {
                val detail = if (it.mode == "until_completion") {
                    "até ${it.completionTarget ?: 0} indivíduo(s) alcançar(em) B"
                } else {
                    "${it.limit ?: 0} ${if (it.mode == "generations") "gerações temporais" else "passos globais"}"
                }
                Text("Duração global: $detail", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            state?.population?.takeIf { active }?.let { PopulationBar(it) }
            cycle?.let {
                Text("Última geração concluída: ${it.generation}", style = MaterialTheme.typography.labelMedium)
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    StatTile("melhor", "%.1f".format(it.bestScore), Modifier.weight(1f))
                    StatTile("média", "%.1f".format(it.meanScore), Modifier.weight(1f))
                    StatTile("conclusão", "%.0f%%".format(it.completionRate * 100), Modifier.weight(1f))
                    StatTile("sobrev.", "%.0f%%".format(it.survivalRate * 100), Modifier.weight(1f))
                }
                if (it.stagnant) StatusPill("Evolução estagnada", NlgTheme.colors.warning)
                if (it.budgetExceeded) StatusPill("Orçamento excedido: ${it.stopReason ?: "sem motivo"}", NlgTheme.colors.warning)
            }
            if (busy) {
                LinearProgressIndicator(Modifier.fillMaxWidth())
                Text(
                    "Executando… uma geração não pode ser cancelada no meio.",
                    style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                if (backgroundRunning) {
                    OutlinedButton(onClick = onBackgroundStop, enabled = !busy) {
                        Text("Parar após geração")
                    }
                } else if (active) {
                    // "Iniciar" abre a visão ao vivo: indivíduos andando rodada a rodada, mapa e chat.
                    Button(onClick = { onLive(summary.id) }, enabled = !busy) {
                        Text(if (liveInProgress) "Continuar" else "Iniciar")
                    }
                    OutlinedButton(onClick = { onFinish(summary.id) }, enabled = !busy) { Text("Finalizar") }
                    OutlinedButton(onClick = { onBackgroundRun(summary.id) }, enabled = !busy) {
                        Text("Segundo plano")
                    }
                } else {
                    Button(onClick = { onResume(summary.id) }, enabled = !busy) { Text("Retomar") }
                }
                TextButton(onClick = { onOpenLab(summary.id) }) { Text("Laboratório") }
                TextButton(onClick = { onDelete(summary.id) }, enabled = !busy && !backgroundRunning) { Text("Excluir") }
            }
            if (active && !liveInProgress && !backgroundRunning) {
                TextButton(onClick = { onRun(summary.id) }, enabled = !busy) { Text("Geração rápida (sem animação)") }
            }
        }
    }
}

/** Barra empilhada com os estados dos indivíduos; cada categoria também aparece por extenso na legenda. */
@Composable
private fun PopulationBar(population: PopulationInfo) {
    val colors = NlgTheme.colors
    val parts = listOf(
        Triple("ativos", population.active, colors.info),
        Triple("concluídos", population.completed, colors.success),
        Triple("falhos", population.failed, MaterialTheme.colorScheme.error),
        Triple("eliminados", population.eliminated, colors.series[3]),
        Triple("tempo esgotado", population.timeout, colors.warning),
        Triple("mortos", population.dead, colors.series[5]),
    )
    val description = "População de ${population.size}: " + parts.joinToString { "${it.second} ${it.first}" }
    Column(Modifier.semantics(mergeDescendants = true) { contentDescription = description }, verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text("População: ${population.size}", style = MaterialTheme.typography.labelMedium)
        val visible = parts.filter { it.second > 0 }
        Row(Modifier.fillMaxWidth().height(10.dp).background(MaterialTheme.colorScheme.surfaceContainerLowest, RoundedCornerShape(50))) {
            visible.forEach { (_, count, color) -> Box(Modifier.weight(count.toFloat()).height(10.dp).background(color)) }
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            // Duas linhas de legenda para caber em telas estreitas.
            Column(verticalArrangement = Arrangement.spacedBy(2.dp), modifier = Modifier.weight(1f)) {
                parts.take(3).forEach { LegendItem(it.third, "${it.second} ${it.first}") }
            }
            Column(verticalArrangement = Arrangement.spacedBy(2.dp), modifier = Modifier.weight(1f)) {
                parts.drop(3).forEach { LegendItem(it.third, "${it.second} ${it.first}") }
            }
        }
    }
}

@Composable
private fun CreateDialog(
    phases: List<PhaseEntry>, existingIds: Set<String>, onDismiss: () -> Unit,
    onConfirm: (String, String, String, Int, Int, Int, Boolean, Int, Int, String, String, Int?, Int?) -> Unit,
) {
    var id by rememberSaveable { mutableStateOf("") }
    var name by rememberSaveable { mutableStateOf("") }
    var phaseId by rememberSaveable { mutableStateOf(phases.firstOrNull()?.phaseId ?: "") }
    var size by rememberSaveable { mutableStateOf("10") }
    var seed by rememberSaveable { mutableStateOf("0") }
    var steps by rememberSaveable { mutableStateOf("10000") }
    var chatDecision by rememberSaveable { mutableStateOf(false) }
    var lifeSteps by rememberSaveable { mutableStateOf(DEFAULT_LIFE_MAX_STEPS.toString()) }
    var lifeFloor by rememberSaveable { mutableStateOf(DEFAULT_LIFE_MINIMUM_SCORE.toString()) }
    var resourceProfile by rememberSaveable { mutableStateOf(MobileResourceProfile.BALANCED.id) }
    var durationMode by rememberSaveable { mutableStateOf("global_steps") }
    var durationLimit by rememberSaveable { mutableStateOf("10000") }
    var completionTarget by rememberSaveable { mutableStateOf("10") }
    var completionTargetEdited by rememberSaveable { mutableStateOf(false) }
    val selectedProfile = MobileResourceProfiles.effectiveProfile(LocalContext.current, resourceProfile)
    val cleanId = id.trim()
    val idError = when {
        cleanId.isEmpty() -> null // ainda não digitou: sem erro, só botão desabilitado
        !IdPattern.matches(cleanId) -> "Use apenas letras, números, _ e -."
        cleanId in existingIds -> "Já existe um experimento com este identificador."
        else -> null
    }
    val sizeValue = size.toIntOrNull()
    val seedValue = seed.toIntOrNull()
    val stepsValue = steps.toIntOrNull()
    val lifeStepsValue = lifeSteps.trim().toIntOrNull()
    val lifeFloorValue = lifeFloor.trim().toIntOrNull()
    val durationLimitValue = durationLimit.trim().toIntOrNull()
    val completionTargetValue = completionTarget.trim().toIntOrNull()
    val valid = cleanId.isNotEmpty() && idError == null && phaseId.isNotBlank() &&
        sizeValue != null && sizeValue >= 1 && sizeValue <= selectedProfile.maxPopulationSize &&
        seedValue != null && stepsValue != null && stepsValue >= 1 &&
        lifeStepsValue != null && lifeStepsValue >= 1 && lifeFloorValue != null &&
        if (durationMode == "until_completion") completionTargetValue != null && completionTargetValue >= 1
        else durationLimitValue != null && durationLimitValue >= 1
    val numbers = KeyboardOptions(keyboardType = KeyboardType.Number)
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Novo experimento") },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(
                    id, { id = it }, label = { Text("Identificador") }, singleLine = true, isError = idError != null,
                    supportingText = { Text(idError ?: "Letras, números, _ e -.") }, modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    name, { name = it }, label = { Text("Nome (opcional)") }, singleLine = true, modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    size, { size = it; if (!completionTargetEdited) completionTarget = it }, label = { Text("Quantidade de indivíduos") }, singleLine = true, keyboardOptions = numbers,
                    isError = sizeValue == null || sizeValue < 1 || sizeValue > selectedProfile.maxPopulationSize,
                    supportingText = { Text("Mínimo 1; máximo ${selectedProfile.maxPopulationSize} no perfil ${selectedProfile.label}.") },
                    modifier = Modifier.fillMaxWidth(),
                )
                Text("Perfil de recursos móveis", style = MaterialTheme.typography.labelLarge)
                MobileResourceProfile.entries.forEach { profile ->
                    Row(
                        Modifier.fillMaxWidth()
                            .selectable(selected = profile.id == resourceProfile, role = Role.RadioButton, onClick = { resourceProfile = profile.id })
                            .padding(vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        RadioButton(selected = profile.id == resourceProfile, onClick = null)
                        Column(Modifier.padding(start = 8.dp)) {
                            Text("${profile.label} · até ${profile.maxPopulationSize} indivíduos", style = MaterialTheme.typography.bodyMedium)
                            Text(profile.description, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
                Text("O modo de economia de energia e a temperatura podem reduzir automaticamente um nível. O limite de memória é calculado com a memória do aparelho no início.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                if (selectedProfile.id != resourceProfile) {
                    Text("Perfil efetivo agora: ${selectedProfile.label}, ajustado para energia/temperatura.", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.tertiary)
                }
                Text("Fase", style = MaterialTheme.typography.labelLarge)
                phases.forEach { phase ->
                    Row(
                        Modifier.fillMaxWidth()
                            .selectable(selected = phase.phaseId == phaseId, role = Role.RadioButton, onClick = { phaseId = phase.phaseId })
                            .padding(vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        RadioButton(selected = phase.phaseId == phaseId, onClick = null)
                        Column(Modifier.padding(start = 8.dp)) {
                            Text(phase.name, style = MaterialTheme.typography.bodyMedium)
                            Text(phase.phaseId, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
                OutlinedTextField(
                    seed, { seed = it }, label = { Text("Semente") }, singleLine = true, keyboardOptions = numbers,
                    isError = seedValue == null, supportingText = { Text("Semente do sorteio inicial.") },
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    steps, { steps = it }, label = { Text("Passos por episódio") }, singleLine = true, keyboardOptions = numbers,
                    isError = stepsValue == null || stepsValue < 1, supportingText = { Text("Inteiro, mínimo 1.") },
                    modifier = Modifier.fillMaxWidth(),
                )
                Text("Duração global do experimento", style = MaterialTheme.typography.labelLarge)
                listOf("global_steps" to "Passos globais", "generations" to "Gerações temporais", "until_completion" to "Até concluir a missão").forEach { (mode, label) ->
                    Row(
                        Modifier.fillMaxWidth().selectable(selected = durationMode == mode, role = Role.RadioButton, onClick = { durationMode = mode }).padding(vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        RadioButton(selected = durationMode == mode, onClick = null)
                        Text(label)
                    }
                }
                if (durationMode == "until_completion") {
                    OutlinedTextField(
                        completionTarget, { completionTarget = it; completionTargetEdited = true }, label = { Text("Indivíduos requeridos que devem alcançar B") },
                        singleLine = true, keyboardOptions = numbers, isError = completionTargetValue == null || completionTargetValue < 1,
                        supportingText = { Text("Somente a avaliação da missão conta como sucesso; morte não conta.") }, modifier = Modifier.fillMaxWidth(),
                    )
                } else {
                    OutlinedTextField(
                        durationLimit, { durationLimit = it }, label = { Text(if (durationMode == "generations") "Quantidade de gerações temporais" else "Passos globais") },
                        singleLine = true, keyboardOptions = numbers, isError = durationLimitValue == null || durationLimitValue < 1,
                        supportingText = { Text("A vida individual continua separada deste relógio.") }, modifier = Modifier.fillMaxWidth(),
                    )
                }
                // O rótulo e o texto de apoio ficam dentro da área tocável; o estado também é lido por extenso.
                Row(
                    Modifier.fillMaxWidth()
                        .toggleable(value = chatDecision, role = Role.Switch, onValueChange = { chatDecision = it })
                        .padding(vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text("Decisão por chat", style = MaterialTheme.typography.labelLarge)
                        Text(
                            if (chatDecision) {
                                "Ligada: cada indivíduo aceita ou ignora ofertas do chat espacial. A rede ganha 3 entradas e 1 saída."
                            } else {
                                "Desligada: o chat não influencia as decisões. Não pode ser alterada pelo app depois de criado."
                            },
                            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    Switch(checked = chatDecision, onCheckedChange = null)
                }
                Text("Vida do indivíduo", style = MaterialTheme.typography.labelLarge)
                OutlinedTextField(
                    lifeSteps, { lifeSteps = it }, label = { Text("Passos por vida") }, singleLine = true, keyboardOptions = numbers,
                    isError = lifeStepsValue == null || lifeStepsValue < 1,
                    supportingText = { Text("A vida termina neste limite. Vale o menor entre ele e os passos por episódio.") },
                    modifier = Modifier.fillMaxWidth(),
                )
                // Teclado de texto: o numérico de alguns aparelhos não tem o sinal de menos.
                OutlinedTextField(
                    lifeFloor, { lifeFloor = it }, label = { Text("Piso de pontuação") }, singleLine = true,
                    isError = lifeFloorValue == null,
                    supportingText = { Text("A vida termina quando a pontuação fica abaixo deste valor. Inteiro, normalmente negativo.") },
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        },
        confirmButton = {
            TextButton(enabled = valid, onClick = {
                onConfirm(cleanId, phaseId, name.trim(), sizeValue!!, seedValue!!, stepsValue!!, chatDecision,
                    lifeStepsValue!!, lifeFloorValue!!, resourceProfile, durationMode,
                    if (durationMode == "until_completion") null else durationLimitValue,
                    if (durationMode == "until_completion") completionTargetValue else null)
            }) { Text("Criar") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cancelar") } },
    )
}
