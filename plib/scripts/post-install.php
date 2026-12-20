<?php
pm_Context::init('tabularis');
// The privileged helper accepts no panel-provided paths or configuration.
if (is_file(dirname(__DIR__) . '/runtime/bundle.json')
    || is_file('/etc/tabularis-plesk/setup.json')
    || (is_file(pm_Context::getVarDir() . 'configured') && is_file('/etc/tabularis-plesk/config.json'))) {
    pm_ApiCli::callSbin('tabularis-service', ['configure']);
}
pm_Settings::set('packageVersion', '0.2.0');
