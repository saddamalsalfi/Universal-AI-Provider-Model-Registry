<?php
// Pass a journal-scoped authorization callback from the OJS plugin.
function journal_chat_models(object $request, callable $canUseChat): array {
    $context=$request->getContext();
    $user=$request->getUser();
    if (!$context || !$user || !$canUseChat($user,$context)) {
        throw new RuntimeException('FORBIDDEN');
    }
    $client = new \UAIREG\Client(getenv('UAIREG_URL'), getenv('UAIREG_TOKEN'));
    return $client->models('portal','chat');
}
