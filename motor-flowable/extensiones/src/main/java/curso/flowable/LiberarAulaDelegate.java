package curso.flowable;

import org.flowable.engine.delegate.DelegateExecution;
import org.flowable.engine.delegate.JavaDelegate;

public class LiberarAulaDelegate implements JavaDelegate {
    @Override
    public void execute(DelegateExecution execution) {
        System.out.println("[WS Aula] Liberando aula " + execution.getVariable("aulaAsignada"));
        execution.removeVariable("aulaAsignada");
    }
}
