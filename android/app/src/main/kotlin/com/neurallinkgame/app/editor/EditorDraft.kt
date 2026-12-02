package com.neurallinkgame.app.editor

import org.json.JSONArray
import org.json.JSONObject

/** Quadrado da grade: `col` cresce para a direita e `row` para baixo (linha 0 = topo). */
data class Cell(val col: Int, val row: Int)

/** Itens que o usuário pode colocar na grade. O `wire` é o tipo aceito pelo núcleo (`grid_phase.py`). */
enum class BlockType(val wire: String, val label: String, val blocksPath: Boolean) {
    Wall("wall", "Parede", true),
    Obstacle("obstacle", "Obstáculo", true),
    Hazard("damage_zone", "Perigo", false),
}

/** Retângulo de quadrados: [w] × [h] a partir de ([col], [row]). */
data class GridBlock(
    val type: BlockType, val col: Int, val row: Int, val w: Int, val h: Int,
    val rotationDegrees: Int = 0,
) {
    init { require(rotationDegrees in setOf(0, 90, 180, 270)) }

    // col/row representam o canto superior esquerdo da caixa ocupada na grade.
    val footprintWidth: Int get() = if (rotationDegrees % 180 == 90) h else w
    val footprintHeight: Int get() = if (rotationDegrees % 180 == 90) w else h

    fun covers(cell: Cell): Boolean =
        cell.col in col until col + footprintWidth &&
            cell.row in row until row + footprintHeight
}

/** Resultado de uma edição: o rascunho (inalterado se houve erro) e a mensagem de recusa, se houver. */
data class EditResult(val draft: EditorDraft, val error: String? = null)

/**
 * Rascunho de fase em grade. Imutável: cada edição devolve um novo rascunho.
 * As regras definitivas são validadas de novo pelo núcleo ao salvar.
 */
data class EditorDraft(
    val name: String,
    val cols: Int,
    val rows: Int,
    val start: Cell? = null,
    val goal: Cell? = null,
    val blocks: List<GridBlock> = emptyList(),
) {
    fun contains(cell: Cell): Boolean = cell.col in 0 until cols && cell.row in 0 until rows

    fun setPoint(isStart: Boolean, cell: Cell): EditResult {
        if (!contains(cell)) return EditResult(this, "Fora da grade.")
        val other = if (isStart) goal else start
        if (cell == other) return EditResult(this, "A e B não podem ocupar o mesmo quadrado.")
        if (blocks.any { it.covers(cell) }) return EditResult(this, "Há um bloco neste quadrado; apague-o antes.")
        return EditResult(if (isStart) copy(start = cell) else copy(goal = cell))
    }

    /** Coloca um retângulo entre dois quadrados (qualquer ordem), cortado nos limites da grade. */
    fun addBlock(type: BlockType, a: Cell, b: Cell): EditResult {
        val c0 = minOf(a.col, b.col).coerceIn(0, cols - 1)
        val c1 = maxOf(a.col, b.col).coerceIn(0, cols - 1)
        val r0 = minOf(a.row, b.row).coerceIn(0, rows - 1)
        val r1 = maxOf(a.row, b.row).coerceIn(0, rows - 1)
        val block = GridBlock(type, c0, r0, c1 - c0 + 1, r1 - r0 + 1)
        if ((start != null && block.covers(start)) || (goal != null && block.covers(goal))) {
            return EditResult(this, "O bloco cobriria o ponto A ou B.")
        }
        if (block in blocks) return EditResult(this)
        if (blocks.size >= MAX_BLOCKS) return EditResult(this, "Limite de $MAX_BLOCKS blocos por fase.")
        return EditResult(copy(blocks = blocks + block))
    }

    /** Bloco de tamanho fixo ancorado no canto superior esquerdo [anchor]; corta na borda da grade. */
    fun addSized(type: BlockType, anchor: Cell, w: Int, h: Int): EditResult =
        addBlock(type, anchor, Cell(anchor.col + w.coerceAtLeast(1) - 1, anchor.row + h.coerceAtLeast(1) - 1))

    /** Move um bloco inteiro pela diferença de células, preservando seu tamanho e tipo. */
    fun moveBlock(index: Int, deltaCol: Int, deltaRow: Int): EditResult {
        val block = blocks.getOrNull(index) ?: return EditResult(this, "Selecione um bloco válido.")
        val moved = block.copy(col = block.col + deltaCol, row = block.row + deltaRow)
        if (moved.col < 0 || moved.row < 0 || moved.col + moved.footprintWidth > cols || moved.row + moved.footprintHeight > rows) {
            return EditResult(this, "O bloco não pode sair dos limites da grade.")
        }
        if ((start != null && moved.covers(start)) || (goal != null && moved.covers(goal))) {
            return EditResult(this, "O bloco não pode cobrir A ou B.")
        }
        val others = blocks.filterIndexed { i, _ -> i != index }
        if (others.any { other ->
                (moved.col until moved.col + moved.w).any { col ->
                    (moved.row until moved.row + moved.h).any { row ->
                        other.covers(Cell(col, row))
                    }
                }
            }) {
            return EditResult(this, "O bloco não pode sobrepor outro bloco.")
        }
        return EditResult(copy(blocks = blocks.mapIndexed { i, item -> if (i == index) moved else item }))
    }

    /** Duplica o bloco deslocando-o uma célula para baixo e à direita. */
    fun duplicateBlock(index: Int): EditResult {
        val block = blocks.getOrNull(index) ?: return EditResult(this, "Selecione um bloco válido.")
        val duplicate = block.copy(col = block.col + 1, row = block.row + 1)
        if (duplicate.col + duplicate.footprintWidth > cols || duplicate.row + duplicate.footprintHeight > rows) {
            return EditResult(this, "Não há espaço para duplicar o bloco nessa direção.")
        }
        if ((start != null && duplicate.covers(start)) || (goal != null && duplicate.covers(goal))) {
            return EditResult(this, "A cópia cobriria o ponto A ou B.")
        }
        if (blocks.any { other ->
                (duplicate.col until duplicate.col + duplicate.w).any { col ->
                    (duplicate.row until duplicate.row + duplicate.h).any { row ->
                        other.covers(Cell(col, row))
                    }
                }
            }) {
            return EditResult(this, "Não há espaço livre para a cópia do bloco.")
        }
        if (blocks.size >= MAX_BLOCKS) return EditResult(this, "Limite de $MAX_BLOCKS blocos por fase.")
        return EditResult(copy(blocks = blocks + duplicate))
    }

    /** Gira o bloco em passos de 90 graus, mantendo o canto superior esquerdo da área ocupada. */
    fun rotateBlock(index: Int): EditResult {
        val block = blocks.getOrNull(index) ?: return EditResult(this, "Selecione um bloco válido.")
        val rotated = block.copy(rotationDegrees = (block.rotationDegrees + 90) % 360)
        if (rotated.col + rotated.footprintWidth > cols ||
            rotated.row + rotated.footprintHeight > rows
        ) {
            return EditResult(this, "A rotação ultrapassaria os limites da grade.")
        }
        if ((start != null && rotated.covers(start)) || (goal != null && rotated.covers(goal))) {
            return EditResult(this, "A rotação ocuparia o ponto A ou B.")
        }
        val others = blocks.filterIndexed { i, _ -> i != index }
        if (others.any { other ->
                (rotated.col until rotated.col + rotated.footprintWidth).any { col ->
                    (rotated.row until rotated.row + rotated.footprintHeight).any { row ->
                        other.covers(Cell(col, row))
                    }
                }
            }) {
            return EditResult(this, "A rotação sobreporia outro bloco.")
        }
        return EditResult(copy(blocks = blocks.mapIndexed { i, item -> if (i == index) rotated else item }))
    }

    fun removeBlock(index: Int): EditResult {
        if (index !in blocks.indices) return EditResult(this, "Selecione um bloco válido.")
        return EditResult(copy(blocks = blocks.filterIndexed { i, _ -> i != index }))
    }

    /** Apaga A/B se estiverem no quadrado; senão, o bloco mais recente que o cobre. */
    fun erase(cell: Cell): EditorDraft = when {
        start == cell -> copy(start = null)
        goal == cell -> copy(goal = null)
        else -> blocks.indexOfLast { it.covers(cell) }.let { index ->
            if (index < 0) this else copy(blocks = blocks.filterIndexed { i, _ -> i != index })
        }
    }

    val isReady: Boolean get() = start != null && goal != null && name.isNotBlank()

    /** Corpo de `phases.create_from_grid`; só chamar com [isReady]. */
    fun toParams(): JSONObject = JSONObject()
        .put("name", name.trim()).put("cols", cols).put("rows", rows)
        .put("start", JSONObject().put("col", start!!.col).put("row", start.row))
        .put("goal", JSONObject().put("col", goal!!.col).put("row", goal.row))
        .put(
            "blocks",
            JSONArray().also { array ->
                blocks.forEach {
                    array.put(JSONObject().put("type", it.type.wire).put("col", it.col).put("row", it.row).put("w", it.w).put("h", it.h).put("rotation_degrees", it.rotationDegrees))
                }
            },
        )

    companion object {
        const val MAX_SIDE = 1000
        const val MAX_BLOCKS = 5000
        /** Tamanhos oferecidos no menu inicial (quadrados por lado). */
        val PRESETS = listOf(10, 20, 50, 100, 400)
    }
}
