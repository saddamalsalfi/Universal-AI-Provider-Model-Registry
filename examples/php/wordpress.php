<?php
defined('ABSPATH') || exit;
add_action('rest_api_init', static function () {
    register_rest_route('portal/v1','/chat-models',[
        'methods'=>'GET',
        'permission_callback'=>static fn()=>current_user_can('use_portal_chat'),
        'callback'=>static function () {
            $client = new \UAIREG\Client(getenv('UAIREG_URL'), getenv('UAIREG_TOKEN'));
            return rest_ensure_response($client->models('portal','chat'));
        }
    ]);
});
