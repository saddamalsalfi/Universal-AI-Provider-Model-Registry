<?php
// Include in a local plugin with Composer autoload and a registered capability.
defined('MOODLE_INTERNAL') || die();
function local_uaireg_models(context $context): array {
    require_login();
    require_capability('local/uaireg:usechat',$context);
    $client = new \UAIREG\Client(getenv('UAIREG_URL'), getenv('UAIREG_TOKEN'));
    return $client->models('portal','chat');
}
