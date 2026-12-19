<?php
/**
 * Plugin Name: UAIREG Private Gateway
 * Description: Adds a permission-checked model list and chat to the WordPress REST API.
 * Version: 0.4.0
 */
defined('ABSPATH') || exit;
require_once __DIR__.'/Service.php';
add_action('rest_api_init',static function () {
    $permission=static fn() => current_user_can('manage_options');
    foreach (['models'=>'GET','chat'=>'POST'] as $action=>$method) {
        register_rest_route('uaireg/v1','/'.$action,[
            'methods'=>$method, 'permission_callback'=>$permission,
            'callback'=>static function ($request) use ($action) {
                try {
                    $ai=new \UAIREG\Service();
                    if ($action==='models') return rest_ensure_response($ai->models());
                    $text=$request->get_param('text');
                    if (!is_string($text) || !trim($text)) return new WP_Error('prompt','Missing text',['status'=>400]);
                    return rest_ensure_response(['output'=>$ai->chat($text)]);
                } catch (\Throwable $e) {
                    return new WP_Error('uaireg','Gateway unavailable',['status'=>502]);
                }
            }
        ]);
    }
});
