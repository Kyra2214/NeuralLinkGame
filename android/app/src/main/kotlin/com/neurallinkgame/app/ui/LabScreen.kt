package com.neurallinkgame.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.neurallinkgame.app.ExperimentComparison
import com.neurallinkgame.app.ExperimentProvenance
import com.neurallinkgame.app.ExperimentSummary
import com.neurallinkgame.app.GenerationMembers
import com.neurallinkgame.app.History
import com.neurallinkgame.app.LearningReport
import com.neurallinkgame.app.MemberInspection
import com.neurallinkgame.app.WeightChangeRow

private fun List<Float>.lastFinite(): Float? = lastOrNull { !it.isNaN() && !it.isInfinite() }

/** Painel do laboratório: histórico por geração do experimento escolhido (somente leitura). */
@Composable
fun LabScreen(
    experiments: List<ExperimentSummary>, selected: String?, history: History?, learning: LearningReport?,
    onSelect: (String) -> Unit, onLoad: (String) -> Unit,
    provenance: ExperimentProvenance? = null, weightChanges: List<WeightChangeRow>? = null,
    members: GenerationMembers? = null, inspection: MemberInspection? = null,
    onInspect: (Int, String) -> Unit = { _, _ -> }, onReplay: () -> Unit = {},
    comparison: ExperimentComparison? = null, comparing: Boolean = false,
    onCompare: (List<String>) -> Unit = {},
) {
    // Sem escolha prévia, abre o primeiro experimento em vez de exigir um toque extra.
    LaunchedEffect(experiments, selected) {
        if (selected == null) experiments.firstOrNull()?.let { onSelect(it.id) }
    }
    LaunchedEffect(selected) { if (selected != null) onLoad(selected) }
    val colors = NlgTheme.colors.series
    ScreenContainer {
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text("Laboratório", style = MaterialTheme.typography.headlineSmall)
                if (selected != null) OutlinedButton(onClick = { onLoad(selected) }) { Text("Atualizar") }
            }
            if (experiments.isEmpty()) {
                EmptyState("Sem experimentos", "Crie um experimento na aba Experimentos para ver o histórico aqui.")
                return@Column
            }
            LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                items(experiments, key = { it.id }) { item ->
                    FilterChip(selected = item.id == selected, onClick = { onSelect(item.id) }, label = { Text(item.name) })
                }
            }
            when {
                selected == null -> Text("Escolha um experimento.", style = MaterialTheme.typography.bodyMedium)
                history == null -> {
                    LinearProgressIndicator(Modifier.fillMaxWidth())
                    Text("Carregando histórico…", style = MaterialTheme.typography.bodyMedium)
                }
                history.isEmpty -> EmptyState("Ainda sem gerações concluídas", "Execute uma geração na aba Experimentos.")
                else -> {
                    val gens = history.generations
                    Text(
                        "${gens.size} gerações registradas (${gens.first()} a ${gens.last()})",
                        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        history.bestScore.lastFinite()?.let { StatTile("melhor pontuação", "%.1f".format(it), Modifier.weight(1f)) }
                        history.completionRate.lastFinite()?.let { StatTile("conclusão", "%.0f%%".format(it * 100), Modifier.weight(1f)) }
                        history.survivalRate.lastFinite()?.let { StatTile("sobrevivência", "%.0f%%".format(it * 100), Modifier.weight(1f)) }
                    }
                    LineChart("Pontuação", listOf(Series("melhor", history.bestScore, colors[0]), Series("média", history.meanScore, colors[2])), gens)
                    LineChart(
                        "Taxas", listOf(Series("conclusão", history.completionRate, colors[1]), Series("sobrevivência", history.survivalRate, colors[0])),
                        gens, percent = true,
                    )
                    LineChart("Diversidade genética", listOf(Series("distância média", history.diversity, colors[3])), gens)
                    LineChart("Descobertas", listOf(Series("novas", history.newDiscoveries, colors[1]), Series("conhecidas", history.knownDiscoveries, colors[2])), gens)
                    LearningSection(learning)
                    ObservabilitySection(provenance, weightChanges)
                    IndividualInspector(members, inspection, onInspect, onReplay)
                    ComparisonSection(experiments, comparison, comparing, onCompare)
                }
            }
        }
    }
}
