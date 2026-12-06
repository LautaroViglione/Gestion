package curso.flowable;

import org.flowable.engine.delegate.BpmnError;
import org.flowable.engine.delegate.DelegateExecution;
import org.flowable.engine.delegate.JavaDelegate;

public class ReservarAulaDelegate implements JavaDelegate {
    @Override
    public void execute(DelegateExecution execution) {
        Object sinAulas = execution.getVariable("simularSinAulas");
        if (Boolean.TRUE.equals(sinAulas) || "true".equalsIgnoreCase(String.valueOf(sinAulas))) {
            throw new BpmnError("SIN_AULAS", "No hay aulas físicas disponibles");
        }
        execution.setVariable("aulaAsignada", "Aula 104 - Pabellón 2");
        System.out.println("[WS Aula] Aula reservada para instancia " + execution.getProcessInstanceId());
    }
}
