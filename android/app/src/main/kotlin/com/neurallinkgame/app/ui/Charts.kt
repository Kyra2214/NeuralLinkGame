package com.neurallinkgame.app.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

data class Series(val label: String, val values: List<Float>, val color: Color)

private fun Float.isUsable(): Boolean = !isNaN() && !isInfinite()

private fun formatValue(value: Float, percent: Boolean): String =
    if (percent) "%.0f%%".format(value * 100f) else if (kotlin.math.abs(value) >= 100f) "%.0f".format(value) else "%.2f".format(value)

/**
 * Gráfico de linhas: séries sobre o mesmo eixo X (geração) e o mesmo eixo Y.
 * Valores ausentes ou não finitos interrompem a linha. A segunda série em diante usa traço
 * tracejado, para não depender só da cor. [percent] formata o eixo Y como porcentagem (valores 0 a 1).
 */
@Composable
fun LineChart(
    title: String, series: List<Series>, generations: List<Int>,
    modifier: Modifier = Modifier, percent: Boolean = false,
) {
    val usable = series.flatMap { it.values }.filter { it.isUsable() }
    Column(modifier.fillMaxWidth().padding(vertical = 8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(title, style = MaterialTheme.typography.titleSmall)
        if (usable.isEmpty()) {
            Text("Sem dados ainda.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            return@Column
        }
        val minY = if (percent) 0f else usable.min()
        val rawMax = if (percent) 1f else usable.max()
        val maxY = if (rawMax <= minY) minY + 1f else rawMax
        val latest = series.map { item -> item.label to item.values.lastOrNull { it.isUsable() } }
        val description = buildString {
            append("Gráfico $title, ${series.maxOf { it.values.size }} gerações. ")
            latest.forEach { (label, value) -> if (value != null) append("$label, último valor ${formatValue(value, percent)}. ") }
        }
        val grid = MaterialTheme.colorScheme.outlineVariant
        val axis = MaterialTheme.colorScheme.outline
        Row(Modifier.fillMaxWidth().semantics { contentDescription = description }) {
            Column(
                Modifier.width(44.dp).height(140.dp).padding(end = 6.dp),
                verticalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(formatValue(maxY, percent), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(formatValue((maxY + minY) / 2f, percent), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(formatValue(minY, percent), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Canvas(Modifier.weight(1f).height(140.dp)) {
                listOf(0f, 0.5f, 1f).forEach { fraction ->
                    val y = size.height * fraction
                    drawLine(if (fraction == 1f) axis else grid, Offset(0f, y), Offset(size.width, y), strokeWidth = if (fraction == 1f) 2f else 1f)
                }
                series.forEachIndexed { index, item ->
                    val count = item.values.size
                    if (count == 0) return@forEachIndexed
                    val stepX = if (count > 1) size.width / (count - 1) else 0f
                    val path = Path()
                    var penDown = false
                    item.values.forEachIndexed { i, value ->
                        if (!value.isUsable()) { penDown = false; return@forEachIndexed }
                        val x = if (count > 1) i * stepX else size.width / 2f
                        val y = size.height - (value - minY) / (maxY - minY) * size.height
                        if (penDown) path.lineTo(x, y) else path.moveTo(x, y)
                        penDown = true
                        if (count <= 30) drawCircle(item.color, radius = 4f, center = Offset(x, y))
                    }
                    drawPath(
                        path, item.color,
                        style = Stroke(
                            width = 4f, cap = StrokeCap.Round,
                            pathEffect = if (index % 2 == 1) PathEffect.dashPathEffect(floatArrayOf(18f, 12f)) else null,
                        ),
                    )
                }
            }
        }
        if (generations.isNotEmpty()) {
            Row(Modifier.fillMaxWidth().padding(start = 44.dp), horizontalArrangement = Arrangement.SpaceBetween) {
                Text("ger. ${generations.first()}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                if (generations.size > 1) {
                    Text("ger. ${generations.last()}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            series.forEachIndexed { index, item ->
                val last = latest[index].second
                LegendItem(item.color, if (last != null) "${item.label}: ${formatValue(last, percent)}" else item.label)
            }
        }
    }
}
