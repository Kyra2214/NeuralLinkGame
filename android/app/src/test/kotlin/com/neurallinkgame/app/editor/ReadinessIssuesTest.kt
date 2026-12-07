package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ReadinessIssuesTest {
    private fun draft(vararg blocks: GridBlock) = EditorDraft(
        name = "Fase", cols = 5, rows = 5,
        start = Cell(0, 4), goal = Cell(4, 1),
        blocks = blocks.toList(),
    )

    @Test
    fun enemyAndMovingObstacleWithoutRouteExplainWhySavingIsBlocked() {
        val d = draft(
            GridBlock(BlockType.Wall, 1, 1, 1, 1),
            GridBlock(BlockType.MovingObstacle, 2, 2, 1, 1),
            GridBlock(BlockType.Enemy, 3, 3, 1, 1),
        )
        val issues = d.readinessIssues()
        assertEquals(listOf(1, 2), issues.map { it.blockIndex })
        assertTrue(issues.all { it.needsRoute })
        assertEquals(false, d.isReady)
    }

    @Test
    fun noIssuesWhenEverythingIsConfigured() {
        val d = draft(GridBlock(BlockType.Wall, 1, 1, 1, 1))
        assertTrue(d.readinessIssues().isEmpty())
        assertTrue(d.isReady)
    }

    @Test
    fun missingPointsAreReported() {
        val d = EditorDraft(name = "Fase", cols = 5, rows = 5)
        assertEquals(2, d.readinessIssues().size)
    }
}
