<?php
declare(strict_types=1);
require_once __DIR__.'/Service.php';

function uaireg_journal($request, callable $canUseAI, ?string $text=null): array {
    $journal=$request->getContext();
    $user=$request->getUser();
    if (!$journal || !$user || !$canUseAI($user,$journal)) {
        throw new RuntimeException('Access denied');
    }
    $ai=new \UAIREG\Service();
    return $text===null ? $ai->models() : ['output'=>$ai->chat($text)];
}
