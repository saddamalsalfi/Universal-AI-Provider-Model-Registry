<?php
defined('MOODLE_INTERNAL') || die();
require_once __DIR__.'/Service.php';

function local_uaireg_models(): array {
    require_login();
    require_capability('moodle/site:config',context_system::instance());
    return (new \UAIREG\Service())->models();
}
function local_uaireg_chat(string $text): string {
    require_login();
    require_sesskey();
    require_capability('moodle/site:config',context_system::instance());
    return (new \UAIREG\Service())->chat($text);
}
