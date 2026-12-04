package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Test

class EditorDraftHierarchyTest {
    private fun draft() = EditorDraft(
        name = "Hierarchy",
        cols = 12,
        rows = 12,
        start = Cell(0, 0),
        goal = Cell(11, 11),
        blocks = listOf(
            GridBlock(
                BlockType.Wall, 1, 1, 1, 1,
                rules = listOf(
                    EditorScenarioRule(
                        condition = EditorRuleCondition(
                            type = "event",
                            eventName = "switch.on",
                            sourceEntityId = "block-0003",
                            targetEntityId = "block-0003",
                        ),
                        actions = listOf(
                            EditorRuleAction(type = "activate_entity", targetEntityId = "block-0002", enabled = true),
                        ),
                    ),
                ),
            ),
            GridBlock(BlockType.Obstacle, 3, 1, 1, 1),
            GridBlock(BlockType.Obstacle, 5, 1, 1, 1),
        ),
    )

    @Test
    fun deletingAnEarlierBlockRemapsReferencesAndMarksRemovedTargetsBroken() {
        val result = draft().removeBlocks(setOf(1))

        assertNull(result.error)
        val rule = result.draft.blocks[0].rules.single()
        assertEquals("block-0002", rule.condition.sourceEntityId)
        assertEquals("block-0002", rule.condition.targetEntityId)
        assertEquals("__missing__:block-0002", rule.actions.single().targetEntityId)
        assertEquals(1, result.draft.brokenReferenceCount(0))
    }

    @Test
    fun teleporterPairBecomesBrokenWhenOnlyOneEndpointRemains() {
        val base = draft()
        val paired = base.copy(
            blocks = listOf(
                GridBlock(BlockType.Teleporter, 1, 1, 1, 1, teleporterPairId = "pair-x"),
                GridBlock(BlockType.Teleporter, 4, 1, 1, 1, teleporterPairId = "pair-x"),
            ),
        )
        val result = paired.removeBlocks(setOf(1))
        assertEquals(1, result.draft.brokenReferenceCount(0))
    }

    @Test
    fun layerCanBeReorderedAndDeletedByMovingBlocksToPrincipal() {
        val withLayers = draft().addLayer("Detalhes").draft.addLayer("Efeitos").draft
        val secondId = withLayers.layers.last().id
        val moved = withLayers.moveLayer(secondId, -1)
        assertNull(moved.error)
        assertNotEquals(withLayers.layers.last().order, moved.draft.layers.last().order)

        val deleted = moved.draft.deleteLayer(secondId)
        assertNull(deleted.error)
        assertEquals("default", deleted.draft.activeLayerId)
        assertEquals(1, deleted.draft.layers.size)
    }
}
