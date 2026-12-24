package vn.edu.qnu.st.nambede.classroom.events;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Events this service listens to, from RabbitMQ. The exchange and the queues are declared here too (declaring them
 * again is harmless), so it does not matter which service starts first.
 *
 * <p>An event that still fails after the listener's retries (application.yml) is rejected and RabbitMQ moves it to
 * {@code nambede.dead-letter} instead of blocking the queue; read it in the RabbitMQ console (http://localhost:15672,
 * Queues). The quorum queue's {@link #DELIVERY_LIMIT} is the safety net when the service dies while handling one.
 */
@Configuration
public class Events {

    public static final String EXCHANGE = "nambede.events";
    public static final String DEAD_LETTER_EXCHANGE = "nambede.dead-letter";
    public static final String DEAD_LETTER_QUEUE = "nambede.dead-letter";
    public static final int DELIVERY_LIMIT = 5;

    /** An admin deleted a user in auth-service. */
    public static final String USER_DELETED = "user.deleted";
    public static final String USER_DELETED_QUEUE = "class-service.user-deleted";

    @Bean
    TopicExchange eventsExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    FanoutExchange deadLetterExchange() {
        return new FanoutExchange(DEAD_LETTER_EXCHANGE, true, false);
    }

    @Bean
    Queue deadLetterQueue() {
        return QueueBuilder.durable(DEAD_LETTER_QUEUE).build();
    }

    @Bean
    Binding deadLetterBinding() {
        return BindingBuilder.bind(deadLetterQueue()).to(deadLetterExchange());
    }

    @Bean
    Queue userDeletedQueue() {
        return QueueBuilder.durable(USER_DELETED_QUEUE).quorum().deliveryLimit(DELIVERY_LIMIT)
                .deadLetterExchange(DEAD_LETTER_EXCHANGE).build();
    }

    @Bean
    Binding userDeletedBinding() {
        return BindingBuilder.bind(userDeletedQueue()).to(eventsExchange()).with(USER_DELETED);
    }
}
