<?php
declare(strict_types=1);
namespace UAIREG;

require_once __DIR__.'/Client.php';

final class Service {
    private readonly Client $api;
    private readonly string $app;
    public function __construct(?string $url=null, #[\SensitiveParameter] ?string $key=null, ?string $app=null){
        $this->app=$app ?? (string)getenv('UAIREG_APP_ID');
        $this->api=new Client($url ?? (string)getenv('UAIREG_URL'),$key ?? (string)getenv('UAIREG_API_KEY'));
    }
    public function models(string $channel='chat'): array {
        return $this->api->models($this->app,$channel);
    }
    public function chat(string $text,?string $target=null): string {
        return $this->api->invoke($this->app,'chat','chat',$text,$target)['output'];
    }
    public function embeddings(string $text,?string $target=null): array {
        return $this->api->invoke($this->app,'system','embeddings',$text,$target)['output'];
    }
}
