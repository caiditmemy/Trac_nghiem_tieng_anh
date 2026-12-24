package vn.edu.qnu.st.nambede.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import vn.edu.qnu.st.nambede.ui.notifications.exerciseIdOf

class NotificationsTest {

    @Test
    fun aNotificationLinkOpensItsExercise() {
        assertEquals(4L, exerciseIdOf("/exercises/4"))
        assertEquals(12L, exerciseIdOf("/exercises/12/"))
    }

    @Test
    fun otherLinksOpenNothing() {
        assertNull(exerciseIdOf(null))
        assertNull(exerciseIdOf("/exercises"))
        assertNull(exerciseIdOf("/exercises/abc"))
        assertNull(exerciseIdOf("/teacher/exercises/4"))
    }
}
