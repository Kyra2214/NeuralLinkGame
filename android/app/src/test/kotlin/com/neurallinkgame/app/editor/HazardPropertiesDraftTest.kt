package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class HazardPropertiesDraftTest {
    private fun draft() = EditorDraft(
        name = "Zonas e armadilhas",
        cols = 12,
        rows = 12,
        start = Cell(0, 0),
        goal = Cell(11, 11),
        blocks = listOf(
            GridBlock(BlockType.Trap, 2, 2, 1, 1),
            GridBlock(BlockType.Hazard, 5, 2, 1, 1),
            GridBlock(BlockType.SafeZone, 8, 2, 1, 1),
        ),
    )

    @Test
    fun trapDamageZoneAndSafeZonePropertiesSurviveRoundTrip() {
        val base = draft()
        val trap = base.updateBlock(
            0, BlockType.Trap, 1, 1,
            radius = 0.8, damage = 2.5, triggerMode = "proximity",
            triggerRange = 1.4, delaySeconds = 0.7,
        )
        assertNull(trap.error)
        val hazard = trap.draft.updateBlock(
            1, BlockType.Hazard, 1, 1,
            radius = 1.1, damage = 3.0, triggerMode = "timed",
            triggerRange = 2.0, delaySeconds = 1.5,
        )
        assertNull(hazard.error)
        val safe = hazard.draft.updateBlock(2, BlockType.SafeZone, 1, 1, radius = 1.25)
        assertNull(safe.error)

        val restored = EditorDraft.fromParams(safe.draft.toParams())
        assertEquals(safe.draft, restored)
        assertEquals(0.8, restored.blocks[0].radius, 0.000001)
        assertEquals(2.5, restored.blocks[0].damage, 0.000001)
        assertEquals("proximity", restored.blocks[0].triggerMode)
        assertEquals(1.4, restored.blocks[0].triggerRange, 0.000001)
        assertEquals(0.7, restored.blocks[0].delaySeconds, 0.000001)
        assertEquals(1.25, restored.blocks[2].radius, 0.000001)
    }

    @Test
    fun customRadiusControlsCircularHitTesting() {
        val result = draft().updateBlock(0, BlockType.Trap, 1, 1, radius = 0.2)
        assertNull(result.error)
        assertFalse(result.draft.blocks.single().covers(Cell(3, 2)))
    }

    @Test
    fun invalidHazardPropertiesAreRejectedWithoutChangingDraft() {
        val original = draft()
        val invalidRadius = original.updateBlock(0, BlockType.Trap, 1, 1, radius = 0.0)
        val invalidDamage = original.updateBlock(0, BlockType.Trap, 1, 1, damage = -1.0)
        val invalidTrigger = original.updateBlock(0, BlockType.Trap, 1, 1, triggerMode = "automatic")
        val invalidRange = original.updateBlock(0, BlockType.Trap, 1, 1, triggerRange = -0.1)
        val invalidDelay = original.updateBlock(0, BlockType.Trap, 1, 1, delaySeconds = -1.0)

        listOf(invalidRadius, invalidDamage, invalidTrigger, invalidRange, invalidDelay).forEach {
            assertNotNull(it.error)
            assertEquals(original.blocks, it.draft.blocks)
        }
    }
}
