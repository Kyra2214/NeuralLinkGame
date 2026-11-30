package com.neurallinkgame.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.neurallinkgame.app.LearningReport
import com.neurallinkgame.app.OffspringComparison
import com.neurallinkgame.app.TrendMetric

private fun Double?.orNaN(): Float = this?.toFloat() ?: Float.NaN

/** Rótulo, formato (`percent`) e valor de cada métrica de tendência, na ordem de exibição. */
private data class MetricLabel(val key: String, val label: String, val percent: Boolean)

private val MetricLabels = listOf(
    MetricLabel("mean_progress", "Progresso até o alvo (média)", true),
    MetricLabel("best_progress", "Progresso até o alvo (melhor)", true),
    MetricLabel("mean_distinct_cells", "Células distintas por vida", false),
    MetricLabel("mean_exploration_efficiency", "Eficiência de exploração", false),
    MetricLabel("mean_repeat_rate", "Repetição de células", true),
    MetricLabel("mean_score", "Pontuação média", false),
    MetricLabel("success_rate", "Chegadas ao alvo", true),
    MetricLabel("floor_rate", "Vidas encerradas pelo piso", true),
)

private fun formatMetric(value: Double, percent: Boolean): String =
    if (percent) "%.0f%%".format(value * 100) else "%.2f".format(value)

private fun signed(value: Double, percent: Boolean): String =
    (if (value >= 0) "+" else "") + formatMetric(value, percent)

/**
 * Indicadores de aprendizado entre gerações (`experiments.learning`), somente leitura.
 * O veredito é uma tendência observada; o texto do núcleo sobre causalidade é sempre exibido.
 */
@Composable
fun LearningSection(report: LearningReport?, modifier: Modifier = Modifier) {
    Column(modifier.fillMaxWidth().padding(top = 8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        HorizontalDivider()
        Text("Aprendizado entre gerações", style = MaterialTheme.typography.titleMedium)
        if (report == null) {
            LinearProgressIndicator(Modifier.fillMaxWidth())
            Text("Carregando indicadores…", style = MaterialTheme.typography.bodySmall)
            return@Column
        }
        val colors = NlgTheme.colors
        val trend = report.trend
        val (verdictText, verdictColor) = when (trend.verdict) {
            "improving" -> "Tendência de melhora" to colors.success
            "worsening" -> "Tendência de piora" to MaterialTheme.colorScheme.error
            "inconclusive" -> "Inconclusivo" to colors.warning
            else -> "Dados insuficientes: ${trend.generationsAnalyzed} de ${trend.minimumGenerations} gerações" to
                MaterialTheme.colorScheme.outline
        }
        StatusPill(verdictText, verdictColor)
        if (trend.caveat.isNotBlank()) {
            Text(trend.caveat, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        if (trend.metrics.isNotEmpty()) {
            Text(
                "${trend.improvedMetrics} métricas melhoraram e ${trend.worsenedMetrics} pioraram " +
                    "(primeiro contra último terço das gerações; variação abaixo de 5% conta como estável).",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            val byKey: Map<String, TrendMetric> = trend.metrics.associateBy { it.key }
            MetricLabels.forEach { item -> byKey[item.key]?.let { MetricRow(item, it) } }
        }

        val gens = report.generations.map { it.generation }
        if (gens.isNotEmpty()) {
            val series = colors.series
            if (report.goalKnown) {
                LineChart(
                    "Progresso até o alvo",
                    listOf(
                        Series("média", report.generations.map { it.meanProgress.orNaN() }, series[0]),
                        Series("melhor", report.generations.map { it.bestProgress.orNaN() }, series[1]),
                    ),
                    gens, percent = true,
                )
            } else {
                Text(
                    "A fase não tem um objetivo de alcançar um ponto, então não há progresso espacial a medir.",
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            LineChart("Células distintas por vida", listOf(Series("média", report.generations.map { it.meanDistinctCells.orNaN() }, series[1])), gens)
            LineChart(
                "Repetição e piso de pontuação",
                listOf(
                    Series("repetição", report.generations.map { it.meanRepeatRate.orNaN() }, series[2]),
                    Series("encerradas pelo piso", report.generations.map { it.floorRate.toFloat() }, series[4]),
                ),
                gens, percent = true,
            )
        }

        val channels = report.channels
        Text("Conhecimento usado", style = MaterialTheme.typography.titleSmall)
        if (channels.active) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                StatTile("células herdadas", channels.inheritedCells.toString(), Modifier.weight(1f))
                StatTile("células do chat", channels.chatCells.toString(), Modifier.weight(1f))
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                StatTile("mensagens recebidas", channels.messagesReceived.toString(), Modifier.weight(1f))
                StatTile("ações reaproveitadas", channels.actionsReused.toString(), Modifier.weight(1f))
            }
        } else {
            Text(
                "Nenhum uso de conhecimento herdado nem de chat registrado nestas gerações " +
                    "(gerações antigas não guardavam esses contadores).",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        report.offspring.lastOrNull()?.let { OffspringBlock(it) }
    }
}

@Composable
private fun MetricRow(label: MetricLabel, metric: TrendMetric) {
    val colors = NlgTheme.colors
    val (text, color) = when (metric.direction) {
        "improved" -> "melhorou" to colors.success
        "worsened" -> "piorou" to MaterialTheme.colorScheme.error
        else -> "estável" to MaterialTheme.colorScheme.outline
    }
    val description = "${label.label}: ${formatMetric(metric.early, label.percent)} para ${formatMetric(metric.late, label.percent)}, $text."
    Row(
        Modifier.fillMaxWidth().semantics(mergeDescendants = true) { contentDescription = description },
        horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(label.label, style = MaterialTheme.typography.bodyMedium)
            Text(
                "${formatMetric(metric.early, label.percent)} → ${formatMetric(metric.late, label.percent)}",
                style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        StatusPill(text, color)
    }
}

@Composable
private fun OffspringBlock(item: OffspringComparison) {
    Text("Filhos contra pais (geração ${item.generation})", style = MaterialTheme.typography.titleSmall)
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        StatTile("acima dos pais", "%.0f%%".format(item.shareAboveParents * 100), Modifier.weight(1f))
        StatTile("Δ pontuação", signed(item.meanScoreDelta, false), Modifier.weight(1f))
        StatTile("Δ células", signed(item.meanDistinctCellsDelta, false), Modifier.weight(1f))
    }
    Text(
        "${item.childrenCompared} filhos comparados com a média dos pais" +
            (item.meanProgressDelta?.let { "; Δ progresso ${signed(it, true)}" } ?: "") + ". " +
            "Isto compara uma geração com a anterior; não separa o efeito da memória, do chat ou do acaso.",
        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}
