<?php
require __DIR__.'/../../sdk/php/src/Client.php';
$client = new \UAIREG\Client(getenv('UAIREG_URL'), getenv('UAIREG_TOKEN'));
echo json_encode($client->models('portal','chat'), JSON_THROW_ON_ERROR);
