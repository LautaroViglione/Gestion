package curso.flowable;

import org.flowable.engine.delegate.DelegateExecution;
import org.flowable.engine.delegate.ExecutionListener;
import org.flowable.engine.impl.util.CommandContextUtil;

public class ContarInstanciasListener implements ExecutionListener {
    private static final long serialVersionUID = 1L;

    @Override
    public void notify(DelegateExecution execution) {
        long activas = CommandContextUtil.getProcessEngineConfiguration()
                .getRuntimeService()
                .createProcessInstanceQuery()
                .processDefinitionKey("gestion_cursos")
                .count();
        long otras = Math.max(0, activas - 1);
        execution.setVariable("cantidadCursosActivos", (int) otras);
    }
}
