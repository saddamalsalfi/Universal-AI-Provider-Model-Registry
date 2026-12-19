<?php
declare(strict_types=1);
namespace UAIREG;

final class Client
{
    private readonly string $base;

    public function __construct(string $url, #[\SensitiveParameter] private readonly string $token)
    {
        $parts = parse_url($url);
        if (!$parts || empty($parts['host']) || array_intersect(['user','pass','query','fragment'], array_keys($parts))
            || !($parts['scheme'] === 'https' || ($parts['scheme'] === 'http'
                && in_array($parts['host'], ['localhost','127.0.0.1'], true)))
            || preg_match('/[\r\n]/', $token)) {
            throw new \InvalidArgumentException('INVALID_CONFIGURATION');
        }
        $this->base = rtrim($url, '/') . '/v1/';
    }

    public function request(string $method, string $path, ?array $payload = null, ?string $key = null): array
    {
        if (!preg_match('~^[a-zA-Z0-9_./?=&%-]+$~D', $path) || str_contains($path, '..')
            || str_starts_with($path, '/') || ($key && preg_match('/[\r\n]/', $key))) {
            throw new \InvalidArgumentException('INVALID_PATH');
        }
        $ch = curl_init($this->base . $path);
        $headers = ['Authorization: Bearer ' . $this->token,'Content-Type: application/json'];
        if ($key !== null) $headers[] = 'Idempotency-Key: ' . $key;
        curl_setopt_array($ch, [
            CURLOPT_CUSTOMREQUEST => $method, CURLOPT_HTTPHEADER => $headers,
            CURLOPT_RETURNTRANSFER => true, CURLOPT_FOLLOWLOCATION => false,
            CURLOPT_CONNECTTIMEOUT => 5, CURLOPT_TIMEOUT => 65, CURLOPT_PROXY => '',
            CURLOPT_SSL_VERIFYPEER => true, CURLOPT_SSL_VERIFYHOST => 2
        ]);
        if ($payload !== null) curl_setopt($ch, CURLOPT_POSTFIELDS, json_encode($payload, JSON_THROW_ON_ERROR));
        $body = curl_exec($ch);
        $code = curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
        if ($body === false || $code < 200 || $code >= 300) throw new \RuntimeException('HTTP_' . $code);
        return json_decode($body, true, 64, JSON_THROW_ON_ERROR);
    }

    public function models(string $app, string $channel): array
    {
        return $this->request('GET', 'runtime/models?' . http_build_query(compact('app','channel')));
    }

    public function invoke(string $app, string $channel, string $operation, string $text, ?string $target_id = null): array
    {
        return $this->request('POST','runtime/invoke',compact('app','channel','operation','text','target_id'));
    }

    public function check(array $body, string $key): array
    {
        return $this->request('POST','checks',$body,$key);
    }
}
