package curso.flowable;

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.flowable.engine.HistoryService;
import org.flowable.engine.RuntimeService;
import org.flowable.engine.delegate.DelegateExecution;
import org.flowable.engine.delegate.ExecutionListener;
import org.flowable.engine.history.HistoricActivityInstance;
import org.flowable.engine.impl.cfg.ProcessEngineConfigurationImpl;
import org.flowable.engine.impl.util.CommandContextUtil;
import org.flowable.engine.runtime.ProcessInstance;

public class ContarInstanciasListener implements ExecutionListener {
    private static final long serialVersionUID = 1L;
    private static final String HABILITAR_ACCESO_ID = "Activity_1eg7zcl";

    @Override
    public void notify(DelegateExecution execution) {
        ProcessEngineConfigurationImpl config = CommandContextUtil.getProcessEngineConfiguration();
        RuntimeService runtimeService = config.getRuntimeService();
        HistoryService historyService = config.getHistoryService();

        List<ProcessInstance> activas = runtimeService.createProcessInstanceQuery()
                .processDefinitionKey("modelo_gestion")
                .list();

        List<HistoricActivityInstance> habilitadas = historyService.createHistoricActivityInstanceQuery()
                .activityId(HABILITAR_ACCESO_ID)
                .finished()
                .list();

        Set<String> idsHabilitadas = new HashSet<>();
        for (HistoricActivityInstance act : habilitadas) {
            if (act.getProcessInstanceId() != null) {
                idsHabilitadas.add(act.getProcessInstanceId());
            }
        }

        int enDesarrollo = 0;
        for (ProcessInstance pi : activas) {
            if (idsHabilitadas.contains(pi.getId())) {
                enDesarrollo++;
            }
        }
        execution.setVariable("cantidadCursosActivos", enDesarrollo);
    }
}
