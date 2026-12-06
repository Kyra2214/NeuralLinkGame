package com.neurallinkgame.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.neurallinkgame.app.ExperimentProvenance
import com.neurallinkgame.app.WeightChangeRow

/**
 * Proveniência e mudanças de pesos do experimento (`experiments.provenance` e
 * `experiments.weight_changes`), somente leitura. Atividade neural, observações e replay por
 * indivíduo ainda não têm tela: exigem escolher uma geração e um indivíduo.
 */
@Composable
fun ObservabilitySection(
    provenance: ExperimentProvenance?,
    weightChanges: List<WeightChangeRow>?,
    modifier: Modifier = Modifier,
) {
    Column(modifier.fillMaxWidth().padding(top = 8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        HorizontalDivider()
        Text("Origem dos dados", style = MaterialTheme.typography.titleMedium)
        if (provenance == null) {
            Text("Carregando…", style = MaterialTheme.typography.bodySmall)
        } else {
            Text(
                "Código ${provenance.codeVersion ?: "não registrado"} · conhecimento " +
                    (provenance.knowledgeVersion ?: "não registrado"),
                style = MaterialTheme.typography.bodyMedium,
            )
            val versions = provenance.generations.flatMap { it.knowledgeVersions }.distinct()
            if (versions.size > 1) {
                Text(
                    "A versão do conhecimento mudou durante o experimento: ${versions.joinToString(", ")}.",
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
        Text("Mudanças de pesos entre gerações", style = MaterialTheme.typography.titleMedium)
        when {
            weightChanges == null -> Text("Carregando…", style = MaterialTheme.typography.bodySmall)
            weightChanges.all { it.offspringPairs == 0 } -> Text(
                "Nenhum par progenitor-descendente registrado.", style = MaterialTheme.typography.bodySmall,
            )
            else -> weightChanges.filter { it.offspringPairs > 0 }.forEach { row ->
                Text(
                    "Geração ${row.generation}: ${row.offspringPairs} pares · " +
                        "variação média ${"%.4f".format(row.meanAbsoluteDelta)} · " +
                        "máxima ${"%.4f".format(row.maximumAbsoluteDelta)}",
                    style = MaterialTheme.typography.bodySmall,
                )
            }
        }
    }
}
