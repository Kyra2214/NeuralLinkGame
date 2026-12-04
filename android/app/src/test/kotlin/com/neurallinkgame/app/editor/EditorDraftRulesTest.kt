package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Test

class EditorDraftRulesTest {
    @Test
    fun scenarioRulesRoundTripThroughEditorDraftParams() {
        val rules = listOf(
            EditorScenarioRule(
                condition = EditorRuleCondition(
                    type = "proximity",
                    targetEntityId = "$" + "agent",
                    radius = 3.5,
                ),
                actions = listOf(
                    EditorRuleAction(
                        type = "emit_event",
                        eventName = "alarm.triggered",
                        payloadJson = """{"zone":"north","level":2}""",
                    ),
                    EditorRuleAction(
                        type = "activate_entity",
                        targetEntityId = "block-0002",
                        enabled = true,
                    ),
                ),
                once = false,
            ),
        )
        val draft = EditorDraft(
            name = "Regras",
            cols = 10,
            rows = 10,
            start = Cell(0, 5),
            goal = Cell(9, 5),
            blocks = listOf(
                GridBlock(BlockType.Wall, 2, 2, 1, 1, rules = rules),
                GridBlock(BlockType.Obstacle, 5, 2, 1, 1),
            ),
        )

        val restored = EditorDraft.fromParams(draft.toParams())

        assertEquals(rules, restored.blocks[0].rules)
    }
}
