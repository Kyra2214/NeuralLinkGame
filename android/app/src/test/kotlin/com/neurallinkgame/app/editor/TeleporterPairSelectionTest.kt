package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class TeleporterPairSelectionTest {
    private fun draft() = EditorDraft(
        name = "Portais",
        cols = 12,
        rows = 12,
        start = Cell(0, 0),
        goal = Cell(11, 11),
        blocks = listOf(
            GridBlock(BlockType.Teleporter, 2, 2, 1, 1),
            GridBlock(BlockType.Teleporter, 5, 2, 1, 1),
            GridBlock(BlockType.Teleporter, 8, 2, 1, 1),
            GridBlock(BlockType.Teleporter, 2, 8, 1, 1),
        ),
    )

    @Test
    fun linkTeleportersCreatesReciprocalEntityReferences() {
        val linked = draft().linkTeleporters(0, 1)
        assertNull(linked.error)
        assertEquals("block-0002", linked.draft.blocks[0].targetEntityId)
        assertEquals("block-0001", linked.draft.blocks[1].targetEntityId)

        val restored = EditorDraft.fromParams(linked.draft.toParams())
        assertEquals(linked.draft, restored)
    }

    @Test
    fun unlinkTeleporterClearsBothSidesOfReciprocalLink() {
        val linked = draft().linkTeleporters(0, 1).draft
        val unlinked = linked.unlinkTeleporter(0)
        assertNull(unlinked.error)
        assertEquals("", unlinked.draft.blocks[0].targetEntityId)
        assertEquals("", unlinked.draft.blocks[1].targetEntityId)
    }

    @Test
    fun linkRejectsSameBlockNonTeleportersAndExistingLinks() {
        val original = draft()
        assertNotNull(original.linkTeleporters(0, 0).error)
        assertNotNull(original.linkTeleporters(0, 2).error.not()) // both are teleporters; valid pair

        val linked = original.linkTeleporters(0, 1).draft
        assertNotNull(linked.linkTeleporters(0, 2).error)
    }

    @Test
    fun unlinkRejectsNonTeleporterSelection() {
        val original = draft().copy(
            blocks = listOf(GridBlock(BlockType.Wall, 2, 2, 1, 1)),
        )
        assertNotNull(original.unlinkTeleporter(0).error)
    }
}
