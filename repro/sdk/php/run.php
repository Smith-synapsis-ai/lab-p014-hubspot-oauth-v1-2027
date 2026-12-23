<?php
// Calls the OAuth methods of HubSpot's PHP SDK against the stand-in and writes what happened to seen.json.
// Start ../standin/serve.mjs first, and run ../compare.mjs after it.
// Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
require __DIR__ . '/vendor/autoload.php';

use Composer\InstalledVersions;
use HubSpot\Config;
use HubSpot\Factory;

const URLS = ['today' => 'http://127.0.0.1:8401', 'gone' => 'http://127.0.0.1:8402', 'gonehtml' => 'http://127.0.0.1:8403'];
const ID = 'lab-client-id';
const SECRET = 'lab-client-secret';
const REDIRECT = 'https://app.example.com/callback';

$lookup = fn ($token, $hint, $secret = SECRET) =>
    fn ($c) => $c->oauth()->v3()->advancedApi()->introspectToken(ID, $secret, $token, $hint);
$exchange = fn ($code) => fn ($c) => $c->oauth()->v3()->advancedApi()->getToken(
    client_id: ID, client_secret: SECRET, code: $code, grant_type: 'authorization_code', redirect_uri: REDIRECT);
$refresh = fn ($token) => fn ($c) => $c->oauth()->v3()->advancedApi()->getToken(
    client_id: ID, client_secret: SECRET, grant_type: 'refresh_token', refresh_token: $token);
// The SDK's own apiRequest, which returns the answer as it came.
$rawLookup = fn ($token) => function ($c) use ($token) {
    $r = $c->apiRequest([
        'method' => 'POST',
        'path' => '/oauth/2026-03/token/introspect',
        'defaultJson' => false,
        'headers' => ['Content-Type' => 'application/x-www-form-urlencoded'],
        'body' => http_build_query(['client_id' => ID, 'client_secret' => SECRET, 'token' => $token,
            'token_type_hint' => 'access_token']),
    ]);
    return ['status' => $r->getStatusCode(), 'body' => json_decode((string) $r->getBody(), true)];
};
$oldLookup = fn ($c) => $c->oauth()->accessTokensApi()->get('lab-access-token');
$oldExchange = fn ($c) => $c->oauth()->tokensApi()->create('authorization_code', 'lab-code', REDIRECT, ID, SECRET);
$oldRefresh = fn ($c) => $c->oauth()->tokensApi()->create('refresh_token', null, null, ID, SECRET, 'lab-refresh-token');

$cases = [
    // the new client, oauth()->v3()
    'introspectToken, active access token' => ['today', $lookup('lab-access-token', 'access_token')],
    'introspectToken, active refresh token' => ['today', $lookup('lab-refresh-token', 'refresh_token')],
    'introspectToken, {"active":false}' => ['today', $lookup('made-up-token', 'access_token')],
    'introspectToken, no client secret' => ['today', $lookup('lab-access-token', 'access_token', null)],
    'getToken, good code' => ['today', $exchange('lab-code')],
    'getToken, unknown code' => ['today', $exchange('made-up-code')],
    'getToken, good refresh token' => ['today', $refresh('lab-refresh-token')],
    'getToken, unknown refresh token' => ['today', $refresh('made-up-token')],
    'getToken, answer without token_use' => ['today', $exchange('lab-code-guide-example')],
    'revokeToken' => ['today', fn ($c) => $c->oauth()->v3()->advancedApi()->revokeToken(
        ID, SECRET, 'lab-refresh-token', 'refresh_token')],
    // the answer as it came
    'apiRequest lookup, active access token' => ['today', $rawLookup('lab-access-token')],
    'apiRequest lookup, {"active":false}' => ['today', $rawLookup('made-up-token')],
    // the old client, on v1
    'accessTokensApi.get, v1 as today' => ['today', $oldLookup],
    'accessTokensApi.get, v1 gone (404, JSON)' => ['gone', $oldLookup],
    'accessTokensApi.get, v1 gone (404, HTML)' => ['gonehtml', $oldLookup],
    'tokensApi.create, v1 as today' => ['today', $oldExchange],
    'tokensApi.create, v1 gone (404, JSON)' => ['gone', $oldExchange],
    'tokensApi.create, refresh, v1 as today' => ['today', $oldRefresh],
    'tokensApi.create, refresh, v1 gone (404, JSON)' => ['gone', $oldRefresh],
];

function describe($value): array
{
    if ($value === null) {
        return ['returned' => 'null'];
    }
    return ['returned' => is_object($value) ? (new ReflectionClass($value))->getShortName() : gettype($value), 'value' => $value];
}

function describeError(Throwable $e): array
{
    $out = ['threw' => (new ReflectionClass($e))->getShortName()];
    if (method_exists($e, 'getResponseBody')) {
        // Guzzle adds the first part of the answer to the message; it is left out here, because the body follows.
        return $out + ['message' => preg_replace('/ response:.*$/s', ' response: …', $e->getMessage()),
            'code' => $e->getCode(), 'body' => $e->getResponseBody()];
    }
    $file = preg_replace('~^.*/vendor/~', '', $e->getFile());
    return $out + ['message' => $e->getMessage(), 'at' => "$file:{$e->getLine()}"];
}

$take = fn ($mode) => json_decode(file_get_contents("http://127.0.0.1:8400/take/$mode"));
$seen = [];
foreach ($cases as $title => [$mode, $call]) {
    $config = new Config();
    $config->setBasePath(URLS[$mode]);
    $take($mode);
    try {
        $result = describe($call(Factory::create(null, $config)));
    } catch (Throwable $e) {
        echo "\n--- $title\n$e\n";
        $result = describeError($e);
    }
    $seen[$title] = ['requests' => $take($mode), 'result' => $result];
}

$version = fn ($name) => ltrim(InstalledVersions::getPrettyVersion($name), 'v');
file_put_contents(__DIR__ . '/seen.json', json_encode([
    'sdk' => "hubspot/api-client {$version('hubspot/api-client')} (Packagist)",
    'runtime' => 'PHP ' . PHP_VERSION . ", guzzle {$version('guzzlehttp/guzzle')}",
    'cases' => $seen,
], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_PRETTY_PRINT | JSON_THROW_ON_ERROR));
