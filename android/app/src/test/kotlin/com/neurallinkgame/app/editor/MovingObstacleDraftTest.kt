package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class MovingObstacleDraftTest {
    private fun draft() = EditorDraft(
        name = "Obstáculo móvel",
        cols = 10,
        rows = 10,
        start = Cell(0, 0),
        goal = Cell(9, 9),
        blocks = listOf(GridBlock(BlockType.MovingObstacle, 3, 3, 1, 1)),
    )

    @Test
    fun routeIsRequiredBeforeDraftCanBeSaved() {
        assertFalse(draft().isReady)
    }

    @Test
    fun routeSpeedAndLoopSurviveGridSerialization() {
        val source = draft().updateBlock(
            0,
            BlockType.MovingObstacle,
            1,
            1,
            route = listOf(Cell(3, 3), Cell(6, 3), Cell(6, 6)),
            speed = 1.5,
            loop = true,
        )
        assertNull(source.error)
        assertTrue(source.draft.isReady)

        val params = source.draft.toParams()
        val properties = params.getJSONArray("blocks").getJSONObject(0).getJSONObject("properties")
        assertEquals(1.5, properties.getDouble("speed"), 0.000001)
        assertTrue(properties.getBoolean("loop"))
        val route = properties.getJSONArray("route")
        assertEquals(3.5, route.getJSONObject(0).getDouble("x"), 0.000001)
        assertEquals(6.5, route.getJSONObject(0).getDouble("y"), 0.000001)

        val restored = EditorDraft.fromParams(params)
        assertEquals(source.draft, restored)
    }

    @Test
    fun routeRejectsRepeatedOrOutOfBoundsPoints() {
        val repeated = draft().updateBlock(
            0, BlockType.MovingObstacle, 1, 1,
            route = listOf(Cell(3, 3), Cell(3, 3)),
        )
        val outside = draft().updateBlock(
            0, BlockType.MovingObstacle, 1, 1,
            route = listOf(Cell(3, 3), Cell(10, 3)),
        )

        assertNotNull(repeated.error)
        assertNotNull(outside.error)
        assertFalse(repeated.draft.isReady)
        assertFalse(outside.draft.isReady)
    }

    @Test
    fun routeRejectsNegativeSpeed() {
        val result = draft().updateBlock(
            0, BlockType.MovingObstacle, 1, 1,
            route = listOf(Cell(3, 3), Cell(6, 3)),
            speed = -0.1,
        )
        assertNotNull(result.error)
        assertFalse(result.draft.isReady)
    }

    @Test
    fun routeRespectsTheRotatedObstacleClearanceAtWorldEdges() {
        val result = draft().updateBlock(
            0, BlockType.MovingObstacle, 2, 1,
            route = listOf(Cell(0, 0), Cell(6, 6)),
        )
        assertNotNull(result.error)
        assertFalse(result.draft.isReady)
    }

}
