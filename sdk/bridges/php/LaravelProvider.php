<?php
declare(strict_types=1);
namespace UAIREG;
require_once __DIR__.'/Service.php';

final class LaravelProvider extends \Illuminate\Support\ServiceProvider {
    public function register(): void {
        $this->app->singleton(Service::class, static fn() => new Service(
            config('services.uaireg.url'),config('services.uaireg.key'),config('services.uaireg.app')
        ));
    }
}
