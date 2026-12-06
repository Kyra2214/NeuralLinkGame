package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class EditorDraftRouteTest {
    private fun draft() = EditorDraft(
        name = "Rotas",
        cols = 12,
        rows = 12,
        start = Cell(0, 0),
        goal = Cell(11, 11),
        blocks = listOf(
            GridBlock(BlockType.MovingObstacle, 2, 2, 1, 1),
            GridBlock(BlockType.Enemy, 6, 6, 1, 1, behavior = "patrol"),
        ),
    )

    @Test
    fun movingObstacleRouteCanBeEditedFromCellPoints() {
        val original = draft()
        val route = listOf(Cell(2, 2), Cell(4, 2), Cell(4, 5))

        val result = original.updateBlock(
            index = 0,
            type = BlockType.MovingObstacle,
            width = 1,
            height = 1,
            route = route,
        )

        assertNull(result.error)
        assertEquals(route, result.draft.blocks[0].route)
    }

    @Test
    fun patrolEnemyRequiresAtLeastTwoDistinctRoutePoints() {
        val original = draft()
        val result = original.updateBlock(
            index = 1,
            type = BlockType.Enemy,
            width = 1,
            height = 1,
            route = listOf(Cell(6, 6)),
        )

        assertNotNull(result.error)
        assertEquals(emptyList<Cell>(), result.draft.blocks[1].route)
    }

    @Test
    fun routeEditingRejectsPointsOutsideTheGrid() {
        val original = draft()
        val result = original.updateBlock(
            index = 0,
            type = BlockType.MovingObstacle,
            width = 1,
            height = 1,
            route = listOf(Cell(2, 2), Cell(15, 2)),
        )

        assertNotNull(result.error)
        assertEquals(emptyList<Cell>(), result.draft.blocks[0].route)
    }
}
