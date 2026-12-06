package ar.edu.unrc.gestion.flowable;

import org.flowable.engine.delegate.DelegateExecution;
import org.flowable.engine.delegate.JavaDelegate;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class PingDelegate implements JavaDelegate {
    private static final Logger LOGGER = LoggerFactory.getLogger(PingDelegate.class);

    @Override
    public void execute(DelegateExecution execution) {
        LOGGER.info("[Gestion] PingDelegate ejecutado en instancia {}", execution.getProcessInstanceId());
        execution.setVariable("extensionJarOk", true);
    }
}
