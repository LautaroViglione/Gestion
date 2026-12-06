package curso.flowable;

import org.flowable.engine.delegate.DelegateExecution;
import org.flowable.engine.delegate.JavaDelegate;

public class LiberarAulaVirtualDelegate implements JavaDelegate {
    @Override
    public void execute(DelegateExecution execution) {
        System.out.println("[Compensación] Liberando aula virtual de instancia " + execution.getProcessInstanceId());
    }
}
