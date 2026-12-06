package ar.edu.unrc.gestion.flowable;

import java.time.Instant;
import org.flowable.engine.delegate.DelegateExecution;
import org.flowable.engine.delegate.ExecutionListener;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class AuditoriaProcesoListener implements ExecutionListener {
    private static final Logger LOGGER = LoggerFactory.getLogger(AuditoriaProcesoListener.class);

    @Override
    public void notify(DelegateExecution execution) {
        String eventName = execution.getEventName();
        String processId = execution.getProcessInstanceId();
        String activityId = execution.getCurrentActivityId() != null ? execution.getCurrentActivityId() : "proceso";
        String timestamp = Instant.now().toString();

        execution.setVariable("ultimo_evento_proceso", eventName + ":" + activityId);
        execution.setVariable("timestamp_ultimo_evento", timestamp);

        LOGGER.info("[Gestion][Proceso] instancia={} evento={} actividad={} ts={}",
                processId, eventName, activityId, timestamp);

        NotificadorBackendClient.enviarEvento(
                "proceso",
                processId,
                activityId,
                eventName,
                "sistema",
                timestamp
        );
    }
}
