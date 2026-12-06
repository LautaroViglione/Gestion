package ar.edu.unrc.gestion.flowable;

import java.time.Instant;
import org.flowable.engine.delegate.TaskListener;
import org.flowable.task.service.delegate.DelegateTask;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class AuditoriaTareaListener implements TaskListener {
    private static final Logger LOGGER = LoggerFactory.getLogger(AuditoriaTareaListener.class);

    @Override
    public void notify(DelegateTask delegateTask) {
        String eventName = delegateTask.getEventName();
        String taskKey = delegateTask.getTaskDefinitionKey();
        String taskId = delegateTask.getId();
        String processId = delegateTask.getProcessInstanceId();
        String assignee = delegateTask.getAssignee() != null ? delegateTask.getAssignee() : "sin_asignar";
        String timestamp = Instant.now().toString();

        delegateTask.setVariable("ultima_tarea_evento", taskKey + ":" + eventName);
        delegateTask.setVariable("timestamp_ultima_tarea", timestamp);

        LOGGER.info("[Gestion][Tarea] instancia={} tarea={} id={} evento={} usuario={} ts={}",
                processId, taskKey, taskId, eventName, assignee, timestamp);

        NotificadorBackendClient.enviarEvento(
                "tarea",
                processId,
                taskKey,
                eventName,
                assignee,
                timestamp
        );
    }
}
