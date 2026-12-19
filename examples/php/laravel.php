<?php
use Illuminate\Support\Facades\Route;
Route::get('/api/chat-models',static function () {
    $client=new \UAIREG\Client(config('services.uaireg.url'),config('services.uaireg.token'));
    return response()->json($client->models('portal','chat'));
})->middleware(['auth','can:use-chat']);
