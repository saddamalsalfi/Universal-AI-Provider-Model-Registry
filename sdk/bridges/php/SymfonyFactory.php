<?php
declare(strict_types=1);
namespace UAIREG;
require_once __DIR__.'/Service.php';

final class SymfonyFactory {
    public static function build(string $url, #[\SensitiveParameter] string $key, string $app): Service {
        return new Service($url,$key,$app);
    }
}
