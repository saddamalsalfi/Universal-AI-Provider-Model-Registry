<?php
require __DIR__.'/../sdk/php/src/Client.php';
$api=new UAIREG\Client(getenv('UAIREG_TEST_URL'),getenv('UAIREG_TEST_TOKEN'));
$rows=$api->models('portal','chat');
if (count($rows)!==1 || $rows[0]['target_id']!==getenv('UAIREG_TEST_TARGET')) exit(1);
if ($api->invoke('portal','chat','chat','ping')['output']!=='Mock: ping') exit(1);
try { $api->invoke('portal','system','chat','ping',$rows[0]['target_id']); exit(1); }
catch (RuntimeException $e) { if ($e->getMessage() !== 'HTTP_403') exit(1); }
echo "PHP: PASS\n";
