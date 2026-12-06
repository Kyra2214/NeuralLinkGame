package com.neurallinkgame.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.neurallinkgame.app.ExperimentComparison
import com.neurallinkgame.app.ExperimentSummary
import com.neurallinkgame.app.settingDifferences

/** Limite de experimentos por comparação: um por cor da paleta de séries do tema. */
private const val MAX_COMPARED = 6

/**
 * Compara experimentos com configurações diferentes (`experiments.compare`), somente leitura: sobrepõe a melhor
 * pontuação e a taxa de conclusão por geração e lista só as configurações que diferem entre eles.
 * As séries são alinhadas pelo índice da geração registrada; experimentos com menos gerações terminam antes.
 */
@Composable
fun ComparisonSection(
    experiments: List<ExperimentSummary>, comparison: ExperimentComparison?, comparing: Boolean,
    onCompare: (List<String>) -> Unit, modifier: Modifier = Modifier,
) {
    if (experiments.size < 2) return
    var chosen by remember { mutableStateOf(listOf<String>()) }
    val colors = NlgTheme.colors.series
    Column(modifier.fillMaxWidth().padding(top = 8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        HorizontalDivider()
        Text("Comparar experimentos", style = MaterialTheme.typography.titleMedium)
        Text(
            "Escolha de 2 a $MAX_COMPARED experimentos.",
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            items(experiments, key = { it.id }) { item ->
                val isChosen = item.id in chosen
                FilterChip(
                    selected = isChosen,
                    onClick = {
                        chosen = if (isChosen) chosen - item.id
                        else if (chosen.size < MAX_COMPARED) chosen + item.id else chosen
                    },
                    label = { Text(item.name) },
                )
            }
        }
        Button(onClick = { onCompare(chosen) }, enabled = chosen.size >= 2 && !comparing) { Text("Comparar") }
        if (comparing) LinearProgressIndicator(Modifier.fillMaxWidth())
        if (comparison == null || comparison.experiments.isEmpty()) return@Column
        val compared = comparison.experiments
        compared.forEachIndexed { index, item ->
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                LegendItem(colors[index % colors.size], item.name)
            }
            Text(
                if (item.latestGeneration == null) "Sem gerações concluídas."
                else "Geração ${item.latestGeneration} · melhor pontuação " +
                    "${item.bestScore?.let { "%.1f".format(it) } ?: "—"} · conclusão " +
                    (item.completionRate?.let { "%.0f%%".format(it * 100) } ?: "—"),
                style = MaterialTheme.typography.bodySmall,
            )
        }
        val longest = compared.map { it.history.generations }.maxByOrNull { it.size }.orEmpty()
        LineChart(
            "Melhor pontuação",
            compared.mapIndexed { i, item -> Series(item.name, item.history.bestScore, colors[i % colors.size]) },
            longest,
        )
        LineChart(
            "Taxa de conclusão",
            compared.mapIndexed { i, item -> Series(item.name, item.history.completionRate, colors[i % colors.size]) },
            longest, percent = true,
        )
        val differences = settingDifferences(comparison)
        Text("Configurações diferentes", style = MaterialTheme.typography.titleSmall)
        if (differences.isEmpty()) {
            Text("Nenhuma diferença de configuração registrada.", style = MaterialTheme.typography.bodySmall)
        } else {
            differences.forEach { difference ->
                Column(Modifier.fillMaxWidth().padding(vertical = 2.dp)) {
                    Text(difference.key, style = MaterialTheme.typography.labelMedium)
                    difference.values.forEachIndexed { i, value ->
                        Text(
                            "${compared[i].name}: ${value ?: "não registrado"}",
                            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
        }
    }
}
