package vn.edu.qnu.st.nambede.classroom.events;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import tools.jackson.databind.json.JsonMapper;
import vn.edu.qnu.st.nambede.classroom.classes.ClassService;

@ExtendWith(MockitoExtension.class)
class UserDeletedListenerTest {

    @Mock
    private ClassService classService;

    private UserDeletedListener listener() {
        return new UserDeletedListener(classService, JsonMapper.builder().build());
    }

    /** The message as auth-service's outbox writes it. */
    private static Message event(long userId, String role) {
        String json = "{\"id\":\"7d1c\",\"type\":\"user.deleted\",\"occurredAt\":\"2026-10-10T08:00:00Z\","
                + "\"data\":{\"userId\":" + userId + ",\"role\":\"" + role + "\"}}";
        return new Message(json.getBytes(StandardCharsets.UTF_8), new MessageProperties());
    }

    @Test
    void aDeletedStudentLeavesEveryClass() {
        listener().onUserDeleted(event(12, "STUDENT"));

        verify(classService).removeDeletedStudent(12L);
    }

    @Test
    void theSameEventTwiceIsHarmless() {
        listener().onUserDeleted(event(12, "STUDENT"));
        listener().onUserDeleted(event(12, "STUDENT"));

        // The second delete finds nothing left; no error either way
        verify(classService, times(2)).removeDeletedStudent(12L);
    }

    @Test
    void aDeletedTeacherKeepsTheirClasses() {
        listener().onUserDeleted(event(3, "TEACHER"));

        verify(classService, never()).removeDeletedStudent(anyLong());
    }

    @Test
    void aMalformedEventFailsSoItEndsInTheDeadLetterQueue() {
        Message broken = new Message("{\"type\":\"user.deleted\"}".getBytes(StandardCharsets.UTF_8), new MessageProperties());

        assertThatThrownBy(() -> listener().onUserDeleted(broken)).isInstanceOf(RuntimeException.class);
        verify(classService, never()).removeDeletedStudent(anyLong());
    }
}
