package vn.edu.qnu.st.nambede.exercise.events;

import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

/**
 * Events between services go through RabbitMQ: one topic exchange, the routing key is the event type.
 * Every service declares the exchange it uses (declaring it again is harmless), so start order does not matter.
 */
@Configuration
@EnableScheduling
public class Events {

    public static final String EXCHANGE = "nambede.events";

    /** A lecturer assigned an exercise: Notification Service tells the students of the class. */
    public static final String EXERCISE_ASSIGNED = "exercise.assigned";

    /** A student submitted an exercise: Learning Service adds the activity points, Notification Service stops reminders. */
    public static final String EXERCISE_SUBMITTED = "exercise.submitted";

    @Bean
    TopicExchange eventsExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }
}
