package com.neurallinkgame.app.editor

/** Seleção temporária de células do editor; não altera o documento nem o mundo físico. */
data class GridCellSelection(val cells: Set<Cell> = emptySet()) {
    fun toggle(draft: EditorDraft, cell: Cell): GridCellSelection? {
        if (!draft.contains(cell)) return null
        if (cell in cells) return copy(cells = cells - cell)
        if (cells.size >= MAX_CELLS) return null
        return copy(cells = cells + cell)
    }

    /** Seleciona o retângulo inclusivo, limitado à grade e ao teto de memória da seleção. */
    fun rectangle(draft: EditorDraft, first: Cell, last: Cell): GridCellSelection? {
        if (draft.cols <= 0 || draft.rows <= 0) return null
        val left = minOf(first.col, last.col).coerceIn(0, draft.cols - 1)
        val right = maxOf(first.col, last.col).coerceIn(0, draft.cols - 1)
        val top = minOf(first.row, last.row).coerceIn(0, draft.rows - 1)
        val bottom = maxOf(first.row, last.row).coerceIn(0, draft.rows - 1)
        val count = (right - left + 1).toLong() * (bottom - top + 1).toLong()
        if (count > MAX_CELLS) return null
        val selected = buildSet {
            for (row in top..bottom) {
                for (col in left..right) add(Cell(col, row))
            }
        }
        return GridCellSelection(selected)
    }

    companion object {
        const val MAX_CELLS = 10_000
    }
}
