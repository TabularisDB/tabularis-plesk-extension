<?php
pm_Context::init('tabularis');
// Normal broker shutdown revokes temporary users. Keep configuration and failed-cleanup journals.
if (is_file('/etc/systemd/system/tabularis-broker.service')
    || is_file('/etc/systemd/system/tabularis-gateway.service')) {
    pm_ApiCli::callSbin('tabularis-service', ['uninstall']);
}
