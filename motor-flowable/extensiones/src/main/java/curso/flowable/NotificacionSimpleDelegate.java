package curso.flowable;

import org.flowable.engine.delegate.DelegateExecution;
import org.flowable.engine.delegate.JavaDelegate;

public class NotificacionSimpleDelegate implements JavaDelegate {
    @Override
    public void execute(DelegateExecution execution) {
        String actividad = execution.getCurrentFlowElement() != null
                ? execution.getCurrentFlowElement().getName() : "Actividad";
        if ("Enviar propuesta".equalsIgnoreCase(actividad)) {
            execution.setVariable("recordatorios", 0);
        } else if ("Enviar recordatorio".equalsIgnoreCase(actividad)) {
            Object r = execution.getVariable("recordatorios");
            int actual = (r instanceof Number) ? ((Number) r).intValue() : 0;
            execution.setVariable("recordatorios", actual + 1);
        }
        System.out.println("[Notificación] " + actividad + " -> Instancia: " + execution.getProcessInstanceId());
    }
}
