package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class EnemyDraftTest {
    private fun draft() = EditorDraft(
        name = "Inimigos",
        cols = 10,
        rows = 10,
        start = Cell(0, 0),
        goal = Cell(9, 9),
        blocks = listOf(GridBlock(BlockType.Enemy, 3, 3, 1, 1)),
    )

    @Test
    fun patrolEnemyRequiresRouteBeforeSaving() {
        assertFalse(draft().isReady)
        val result = draft().updateBlock(
            0, BlockType.Enemy, 1, 1,
            route = listOf(Cell(3, 3), Cell(6, 3)),
            speed = 1.5, loop = true,
        )
        assertNull(result.error)
        assertTrue(result.draft.isReady)
    }

    @Test
    fun patrolPursueAndGuardSettingsSurviveRoundTrip() {
        val patrol = draft().updateBlock(
            0, BlockType.Enemy, 1, 1,
            route = listOf(Cell(3, 3), Cell(6, 3)),
            speed = 1.5, loop = true,
            behavior = "patrol", detectionRange = 7.0, fovDegrees = 120.0,
            guardRadius = 2.5, objective = "protect",
        )
        assertNull(patrol.error)
        val restoredPatrol = EditorDraft.fromParams(patrol.draft.toParams())
        assertEquals(patrol.draft, restoredPatrol)
        assertEquals("patrol", restoredPatrol.blocks.single().behavior)

        val pursue = draft().updateBlock(
            0, BlockType.Enemy, 1, 1,
            behavior = "pursue", targetEntityId = "start",
            speed = 1.7, detectionRange = 7.0, fovDegrees = 120.0,
        )
        assertNull(pursue.error)
        val restoredPursue = EditorDraft.fromParams(pursue.draft.toParams())
        assertEquals(pursue.draft, restoredPursue)
        assertEquals("start", restoredPursue.blocks.single().targetEntityId)

        val guard = draft().updateBlock(
            0, BlockType.Enemy, 1, 1,
            behavior = "guard", targetEntityId = "start", guardTargetId = "goal",
            speed = 1.2, detectionRange = 4.0, guardRadius = 2.5,
        )
        assertNull(guard.error)
        val restoredGuard = EditorDraft.fromParams(guard.draft.toParams())
        assertEquals(guard.draft, restoredGuard)
        assertEquals("goal", restoredGuard.blocks.single().guardTargetId)
    }

    @Test
    fun enemyRejectsMissingTargetsInvalidFovAndUnsafeRoute() {
        val missingPursuitTarget = draft().updateBlock(
            0, BlockType.Enemy, 1, 1, behavior = "pursue",
        )
        val missingGuardTarget = draft().updateBlock(
            0, BlockType.Enemy, 1, 1, behavior = "guard", targetEntityId = "start",
        )
        val invalidFov = draft().updateBlock(
            0, BlockType.Enemy, 1, 1, behavior = "pursue",
            targetEntityId = "start", fovDegrees = 361.0,
        )
        val unsafeRoute = draft().updateBlock(
            0, BlockType.Enemy, 1, 1, behavior = "patrol",
            route = listOf(Cell(0, 0), Cell(6, 6)), radius = 0.8,
        )

        listOf(missingPursuitTarget, missingGuardTarget, invalidFov, unsafeRoute).forEach {
            assertNotNull(it.error)
            assertFalse(it.draft.isReady)
        }
    }
}
