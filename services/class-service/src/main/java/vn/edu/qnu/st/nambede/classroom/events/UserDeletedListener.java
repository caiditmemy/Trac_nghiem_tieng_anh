package vn.edu.qnu.st.nambede.classroom.events;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import vn.edu.qnu.st.nambede.classroom.classes.ClassService;
import vn.edu.qnu.st.nambede.classroom.common.RequestIdFilter;

/**
 * {@code user.deleted} from auth-service: a deleted student leaves every class, so class_db keeps no row about them.
 * A deleted teacher's classes stay (their exercises and scores still matter); an admin sees them with no teacher name.
 *
 * <p>Receiving the same event twice is harmless: the second time there is nothing left to delete.
 */
@Component
public class UserDeletedListener {

    private static final Logger log = LoggerFactory.getLogger(UserDeletedListener.class);

    private final ClassService classService;
    private final JsonMapper jsonMapper;

    public UserDeletedListener(ClassService classService, JsonMapper jsonMapper) {
        this.classService = classService;
        this.jsonMapper = jsonMapper;
    }

    @RabbitListener(queues = Events.USER_DELETED_QUEUE)
    public void onUserDeleted(Message message) {
        JsonNode event = jsonMapper.readTree(message.getBody());
        // Log under the id of the admin's request that deleted the user
        JsonNode requestId = event.get("requestId");
        if (requestId != null && requestId.isString()) {
            MDC.put(RequestIdFilter.MDC_KEY, requestId.asString());
        }
        try {
            JsonNode data = event.required("data");
            long userId = data.required("userId").asLong();
            String role = data.required("role").asString();
            if ("STUDENT".equals(role)) {
                int classes = classService.removeDeletedStudent(userId);
                log.info("Deleted student {} removed from {} class(es)", userId, classes);
            } else {
                log.info("Deleted {} {}: nothing to remove in class-service", role.toLowerCase(), userId);
            }
        } finally {
            MDC.remove(RequestIdFilter.MDC_KEY);
        }
    }
}
