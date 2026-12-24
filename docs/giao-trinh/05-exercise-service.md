# Bài 5. Exercise Service: gọi service khác, bản sao câu hỏi, chấm điểm

## Mục tiêu

- Hiểu vì sao bài tập **chép** câu hỏi thay vì trỏ tới ngân hàng câu hỏi.
- Lần theo luồng giao bài, làm bài, nộp bài, chấm điểm.
- Biết cách một service gọi hai service khác, đặt timeout, và đổi lỗi của service kia thành mã trả về hợp lý.
- Hiểu cách báo điểm sang Learning Service bằng **sự kiện** qua bảng outbox và RabbitMQ, để không mất điểm kể cả khi Learning Service hay RabbitMQ đang tắt.

## Đọc code

Thư mục gốc: `services/exercise-service/src/main/java/vn/edu/qnu/st/nambede/exercise/`.

1. `service/ExerciseService.java`: phía giảng viên (giao bài, danh sách, bảng điểm, xóa).
2. `service/SubmissionService.java`: phía sinh viên (mở bài, lưu đáp án, nộp).
3. `service/Grading.java`: công thức điểm thang 10.
4. `events/Outbox.java`, `events/OutboxPublisher.java`, `service/ExerciseSubmitted.java`: sự kiện `exercise.submitted` qua outbox và RabbitMQ.
5. `clients/RemoteServices.java`, `clients/ClassClient.java`, `clients/LearningClient.java`: gọi Class và Learning Service.
6. `src/main/resources/db/migration/V1__init.sql`, `V2__exercise_flow.sql`, `V3__outbox.sql`: bảng.

## 1. Dữ liệu

```mermaid
erDiagram
    exercises ||--o{ exercise_questions : "có các câu (bản sao)"
    exercises ||--o{ submissions : "có các bài làm"
    submissions ||--o{ submission_answers : "có các đáp án"
    exercise_questions ||--o{ submission_answers : "được trả lời"
    exercises {
        bigint class_id "id lớp, của Class Service"
        bigint teacher_id "id giảng viên, của Auth Service"
        timestamptz due_at "hạn nộp"
    }
    exercise_questions {
        bigint source_question_id "id câu gốc trong ngân hàng, chỉ để tham khảo"
        text content "nội dung đã chép"
        varchar correct_option "đáp án đúng đã chép"
    }
    submissions {
        bigint student_id
        numeric score "thang 10, 2 chữ số"
        int correct_count
    }
```

- Ràng buộc `UNIQUE (exercise_id, student_id)` trên `submissions`: mỗi sinh viên **một** bài làm cho mỗi bài tập.
- `V2__exercise_flow.sql` là ví dụ migration sửa bảng đã có: bỏ hai cột hẹn giờ không dùng, bắt buộc `due_at`, thêm `correct_count`. Không ai sửa `V1` sau khi nó đã chạy; muốn đổi bảng thì thêm file mới.

## 2. Giao bài: bản sao câu hỏi

```mermaid
sequenceDiagram
    participant T as Giảng viên
    participant E as Exercise Service
    participant C as Class Service
    participant L as Learning Service
    T->>E: POST /exercises {classId, title, dueAt, questionIds}
    E->>E: hạn nộp phải sau hiện tại (400 nếu không), kiểm tra trước mọi lời gọi
    E->>C: GET /classes/{classId} (token giảng viên)
    C-->>E: thông tin lớp, có teacherId
    E->>E: teacherId khác người gọi thì 403
    loop từng id câu hỏi, đã bỏ id trùng
        E->>L: GET /questions/{id}
        L-->>E: nội dung, 4 đáp án, đáp án đúng, giải thích
        E->>E: chép thành ExerciseQuestion
    end
    E->>E: lưu bài tập và các bản sao
    E-->>T: 201
```

Đoạn chép trong `ExerciseService.create`:

```java
int position = 1;
for (Long questionId : new LinkedHashSet<>(request.questionIds())) {
    BankQuestion question = learningClient.findQuestion(questionId, authorization)
            .orElseThrow(() -> ApiException.badRequest("Question " + questionId + " does not exist"));
    // A copy, not a link: later edits in the question bank must not change this exercise or its scores
    exercise.addQuestion(new ExerciseQuestion(question.id(), position++, question.content(), question.optionA(),
            question.optionB(), question.optionC(), question.optionD(), question.correctOption(),
            question.explanation()));
}
exercises.save(exercise);
```

**Vì sao chép?** Giả sử bài tập chỉ lưu id câu hỏi. Tuần sau giảng viên sửa đáp án đúng của câu 5 trong ngân hàng: điểm của mọi sinh viên đã nộp tự nhiên thay đổi; câu bị xóa thì bài cũ hỏng. Chép nội dung **lúc giao bài** làm bài tập thành một bản "đông cứng", không phụ thuộc vào ngân hàng nữa, và Exercise Service chấm điểm mà không cần gọi Learning Service. Cái giá là dữ liệu bị lặp, nhưng đó đúng là điều ta muốn: lịch sử không đổi.

Vài chi tiết:

- `LinkedHashSet` bỏ id trùng mà **giữ nguyên thứ tự** giảng viên chọn: `[7, 8, 7]` thành 2 câu.
- Tối đa 50 câu (`@Size(max = 50)` trong `CreateExerciseRequest`).
- Kiểm tra hạn nộp **trước** mọi lời gọi mạng: dữ liệu sai thì báo ngay, không tốn công gọi service khác.

## 3. Làm bài, nộp bài, chấm điểm

**Mở bài** (`POST /exercises/{id}/start`), trong `SubmissionService.start`:

1. Đã có bài làm thì trả lại bài đó (đang làm dở hoặc đã nộp).
2. Chưa có: hỏi Class Service sinh viên có trong lớp không. Không có thì 403.

   ```java
   // Exercise Service asks Class Service whether the student is in the class
   if (!classClient.isMember(exercise.getClassId(), student.id(), authorization)) {
       throw new ApiException(HttpStatus.FORBIDDEN, "You are not in the class of this exercise");
   }
   ```

3. Quá hạn thì 409. Còn hạn thì tạo bài làm mới.

**Lưu đáp án** (`POST /submissions/{id}/answer`): gọi mỗi lần sinh viên chọn một đáp án. Đáp án được ghi đè, nên chọn lại bao nhiêu lần cũng được. Bài của người khác: 403; đã nộp hoặc quá hạn: 409; câu không thuộc bài: 400; đáp án ngoài A–D: 400.

**Nộp** (`POST /submissions/{id}/submit`):

```java
int correct = (int) questions.stream()
        .filter(question -> submission.answerFor(question.getId())
                .map(answer -> question.getCorrectOption().equals(answer.getChosenOption())).orElse(false))
        .count();
submission.grade(Instant.now(), Grading.scoreOutOf10(correct, questions.size()), correct);
Exercise exercise = submission.getExercise();
outbox.add(Events.EXERCISE_SUBMITTED, new ExerciseSubmitted(submission.getId(), exercise.getId(),
        exercise.getTitle(), exercise.getClassId(), submission.getStudentId(), correct, questions.size(),
        submission.getScore(), submission.getSubmittedAt()));
```

```java
public static BigDecimal scoreOutOf10(int correct, int total) {
    if (total <= 0) { return BigDecimal.ZERO.setScale(2); }
    return BigDecimal.valueOf(correct).multiply(BigDecimal.TEN).divide(BigDecimal.valueOf(total), 2, RoundingMode.HALF_UP);
}
```

- So với **đáp án trong bản sao**, không gọi ngân hàng câu hỏi.
- Câu bỏ trống tính là sai. 2/3 câu đúng được 6,67; 1/3 được 3,33.
- Dùng `BigDecimal` thay `double` để điểm không bị sai số kiểu 6.666666…; cột `score` là `NUMERIC(5,2)`.
- Không có hẹn giờ hay tự nộp: bài bỏ dở mà quá hạn thì vẫn ở trạng thái đang làm, không có điểm.

## 4. Báo điểm bằng sự kiện: outbox và RabbitMQ

Nộp bài xong, sinh viên được **+20 điểm hoạt động, cộng 1 điểm mỗi câu đúng**, và được tính một ngày học vào streak. Điểm do Learning Service giữ. Exercise Service không gọi Learning Service mà **phát sự kiện** `exercise.submitted` lên RabbitMQ; Learning Service nghe và tự cộng điểm (bài 8, mục 7).

Gửi thẳng lên RabbitMQ ngay trong `submit` thì sai theo hai kiểu:

- Gửi **trước** khi commit: sự kiện đã đi mà transaction lại rollback, sinh viên được điểm cho một bài chưa nộp.
- Gửi **sau** khi commit: đúng lúc đó RabbitMQ tắt, hoặc service dừng giữa chừng, thì sự kiện mất.

Mẫu **transactional outbox** tránh được cả hai. Sự kiện được ghi vào bảng `outbox_events` của chính `exercise_db`, **trong cùng transaction** với việc chấm điểm (đoạn code ở mục 3). Commit thì có cả điểm lẫn sự kiện, rollback thì không có cái nào. Sau đó `OutboxPublisher` chạy mỗi 2 giây, gửi các sự kiện chưa gửi theo đúng thứ tự, và chỉ ghi `published_at` khi RabbitMQ đã **xác nhận** đã nhận (publisher confirm):

```java
@Scheduled(fixedDelayString = "${app.events.publish-interval-ms:2000}")
@Transactional
public int publishPending() {
    List<OutboxEvent> pending = repository.findTop100ByPublishedAtIsNullOrderByCreatedAtAsc();
    for (OutboxEvent event : pending) {
        try {
            send(event); // send, then waitForConfirmsOrDie
        } catch (AmqpException ex) {
            // Keep the order: stop here and start again from this event on the next run
            break;
        }
        event.markPublished(Instant.now());
    }
    ...
}
```

```mermaid
sequenceDiagram
    participant S as Sinh viên
    participant E as Exercise Service
    participant DB as exercise_db
    participant R as RabbitMQ
    participant L as Learning Service
    S->>E: POST /submissions/50/submit
    E->>DB: chấm điểm + một dòng outbox_events, COMMIT
    E-->>S: 200 kết quả bài làm
    loop mỗi 2 giây
        E->>DB: các sự kiện chưa gửi
        E->>R: exercise.submitted (routing key)
        R-->>E: xác nhận đã nhận
        E->>DB: published_at = bây giờ
    end
    R->>L: exercise.submitted (queue learning-service.events)
    L->>L: +20 + số câu đúng, khóa EXERCISE:50, ngày học
    L-->>R: ack
```

Bốn quyết định thiết kế:

1. **Sự kiện mang đủ dữ liệu**: số câu đúng, điểm, giờ nộp, tên bài. Learning Service không phải gọi ngược lại Exercise Service. Trước Phase 10, Learning Service đọc lại bài làm qua `GET /submissions/{id}`, nên hai service phụ thuộc lẫn nhau; giờ chỉ còn chiều Exercise → Learning (lấy câu hỏi khi giao bài).
2. **Ít nhất một lần** (at least once): service dừng đúng giữa lúc RabbitMQ xác nhận và lúc ghi `published_at` thì sự kiện sẽ được gửi lại. Learning Service nhận trùng cũng không sao, vì mỗi bài chỉ được cộng điểm một lần nhờ khóa `EXERCISE:<id>` (**idempotent**).
3. **Ai được phát sự kiện**: chỉ các service có tài khoản RabbitMQ trong mạng Docker, không phải client. Trước đây Learning Service có API `POST /activities/exercise` mà sinh viên cũng gọi được bằng token của mình, nên nó phải đọc lại bài làm để khỏi bị lừa. Giờ API đó không còn.
4. **Nộp bài không bao giờ hỏng vì phần phụ**: Learning Service tắt thì sự kiện nằm chờ trong queue; RabbitMQ tắt thì sự kiện nằm chờ trong bảng outbox. Bật lại là điểm được cộng. Cái giá là điểm đến **trễ** vài giây (nhất quán sau, eventual consistency), và hệ thống có thêm một thành phần phải vận hành.

## 5. Gọi service khác an toàn

Cả hai client dùng chung cấu hình trong `RemoteServices`:

```java
// HTTP/1.1: the JDK client otherwise asks for an h2c upgrade, which uvicorn (learning-service) refuses on POST
HttpClient httpClient = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofSeconds(2)).build();
JdkClientHttpRequestFactory requestFactory = new JdkClientHttpRequestFactory(httpClient);
requestFactory.setReadTimeout(Duration.ofSeconds(5));
```

Dòng ép HTTP/1.1 là một lỗi thật đã gặp khi làm dự án: HTTP client của Java mặc định thử nâng cấp lên HTTP/2, máy chủ uvicorn của Learning Service từ chối với request có body, nên mọi `POST` sang Learning Service đều lỗi. Bài học: hai service khác ngôn ngữ, khác máy chủ HTTP, thì phải thử thật lời gọi giữa chúng.

Lỗi của service được gọi được đổi thành mã phù hợp cho người gọi (sự kiện `exercise.submitted` không nằm trong bảng này vì không gọi trực tiếp: RabbitMQ tắt thì sự kiện chờ trong outbox):

| Lời gọi | Service kia trả | Exercise Service trả |
|---|---|---|
| `GET /classes/{id}` | 404 / 403 | 404 / 403 |
| `GET /classes/{id}/students/{sid}/exists` | 404, 403 | coi như không trong lớp, rồi 403 |
| `GET /questions/{id}` | 404 | 400 "Question X does not exist" |
| bất kỳ | không trả lời, lỗi khác | **502** "class-service is unavailable" / "learning-service is unavailable" |

## 6. Bảng điểm

`GET /exercises/{id}/results` (giảng viên giao bài hoặc admin) trả mỗi sinh viên trong lớp một dòng với trạng thái chưa làm, đang làm hoặc đã nộp; điểm trung bình của các bài đã nộp; và **tỉ lệ đúng từng câu**, giúp giảng viên thấy câu nào cả lớp hay sai. Danh sách sinh viên lấy từ Class Service, nên Class Service tắt thì bảng điểm trả 502.

## 7. Test

| File | Kiểm tra gì |
|---|---|
| `service/ExerciseServiceTest` (4 test) | Câu trùng chỉ chép một lần, đủ các trường; hạn nộp sai thì 400 và không gọi Class Service; không phải giảng viên của lớp 403; câu không tồn tại 400 và không lưu; bảng điểm có trung bình 6,67 và tỉ lệ đúng `[100, 100, 0]` |
| `service/SubmissionServiceTest` (8 test) | Mở bài, mở lại; ngoài lớp 403; quá hạn 409; nộp 1/3 được 3,33 và ghi sự kiện `exercise.submitted` đủ dữ liệu vào outbox; nộp hai lần 409 và chỉ một sự kiện; bài người khác 403 |
| `events/OutboxPublisherTest` (4 test) | Gửi theo thứ tự, chờ xác nhận rồi mới đánh dấu đã gửi; RabbitMQ tắt thì giữ lại; lỗi giữa chừng thì dừng để giữ thứ tự; nội dung JSON của sự kiện |
| `service/GradingTest` | `@ParameterizedTest` 6 trường hợp: 8/10, 1/3, 2/3, 0/5, 5/5, 0/0 |
| `web/ExerciseControllerTest` (5 test) | Phân quyền theo vai trò; đáp án `E` bị 400 |

## Thực hành

1. Giao một bài với `questionIds` có id lặp lại (qua Swagger, token `teacher1`). Bài có mấy câu?
2. **Bản sao**: giao một bài, sửa đáp án đúng của một câu trong ngân hàng, rồi cho sinh viên làm bài đó. Bài chấm theo đáp án cũ hay mới? Tìm dòng code quyết định điều này.
3. Tắt Learning Service (`docker compose stop learning-service`), cho `student3` nộp bài đang làm dở. Nộp có thành công không? Mở http://localhost:15672 (nambede / nambede), tab Queues: queue `learning-service.events` đang giữ mấy message? Bật lại Learning Service: điểm của bài đó được cộng sau bao lâu?
4. Tắt Class Service, cho `student4` mở một bài mới (giao một bài cho lớp Lập trình Web trước). Nhận mã gì? Bật lại.
5. Sửa `Grading` làm tròn xuống (`RoundingMode.DOWN`), chạy `GradingTest`: test nào hỏng? Hoàn tác.
6. Làm lại thực hành 3 nhưng tắt **RabbitMQ** (`docker compose stop rabbitmq`). Trong lúc RabbitMQ tắt, xem sự kiện nằm ở đâu: `docker compose exec postgres psql -U nambede exercise_db -c "select event_type, created_at, published_at from outbox_events order by created_at desc limit 3"`. Bật lại RabbitMQ rồi chạy lại câu lệnh đó.

## Câu hỏi ôn tập

1. Vì sao không chỉ lưu id câu hỏi trong bài tập? Cái giá của việc chép là gì?
2. Vì sao sự kiện được ghi vào bảng outbox trong cùng transaction, thay vì gửi thẳng lên RabbitMQ trước hoặc sau khi commit?
3. Một sự kiện có thể được gửi hai lần trong trường hợp nào? Vì sao Learning Service không cộng điểm hai lần?
4. Vì sao Learning Service bây giờ tin con số trong sự kiện, trong khi trước đây phải đọc lại bài làm từ Exercise Service?
