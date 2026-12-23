<?php
// Calls the OAuth methods of HubSpot's new PHP SDK (hubspot/sdk, alpha) against the stand-in and writes seen.json.
// Start ../standin/serve.mjs first, and run ../compare.mjs after it.
// Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
require __DIR__ . '/vendor/autoload.php';

use Composer\InstalledVersions;
use GuzzleHttp\Psr7\Utils;
use HubSpotSDK\Auth\OAuth\TokenInfoResponseBaseIf;
use HubSpotSDK\Auth\OAuth\TokenResponseIf;
use HubSpotSDK\Client;
use Psr\Http\Client\ClientInterface;
use Psr\Http\Message\RequestInterface;
use Psr\Http\Message\ResponseInterface;

const URL = 'http://127.0.0.1:8404'; // the stand-in that refuses JSON on /oauth/2026-03/, as HubSpot did
const ID = 'lab-client-id';
const SECRET = 'lab-client-secret';
const REDIRECT = 'https://app.example.com/callback';

// An HTTP client that puts our form into the request of the SDK. Used in the "form put back" cases only.
final class WithForm implements ClientInterface
{
    public function __construct(private array $form) {}

    public function sendRequest(RequestInterface $request): ResponseInterface
    {
        return (new GuzzleHttp\Client())->sendRequest($request->withBody(Utils::streamFor(http_build_query($this->form))));
    }
}

$lookupForm = fn ($token, $hint, $secret = SECRET) => array_filter(
    ['client_id' => ID, 'client_secret' => $secret, 'token' => $token, 'token_type_hint' => $hint]);
$codeForm = fn ($code) => ['client_id' => ID, 'client_secret' => SECRET, 'grant_type' => 'authorization_code',
    'code' => $code, 'redirect_uri' => REDIRECT];
$refreshForm = fn ($token) => ['client_id' => ID, 'client_secret' => SECRET, 'grant_type' => 'refresh_token',
    'refresh_token' => $token];

// the SDK's own methods
$lookup = fn ($token, $hint, $secret = SECRET, $options = null) => fn ($c) => $c->auth->oauth->introspectToken(
    token: $token, clientID: ID, clientSecret: $secret, tokenTypeHint: $hint, requestOptions: $options);
$exchange = fn ($code, $options = null) => fn ($c) => $c->auth->oauth->createToken(clientID: ID, clientSecret: SECRET,
    code: $code, grantType: 'authorization_code', redirectUri: REDIRECT, requestOptions: $options);
$refresh = fn ($token) => fn ($c) => $c->auth->oauth->createToken(
    clientID: ID, clientSecret: SECRET, grantType: 'refresh_token', refreshToken: $token);

// the same calls with a form that we make ourselves, sent with the SDK's $client->request and read into its own types
$form = fn ($path, $convert, $fields) => fn ($c) => $c->request(
    method: 'post',
    path: "oauth/2026-03/$path",
    headers: ['Content-Type' => 'application/x-www-form-urlencoded'],
    body: http_build_query($fields),
    convert: $convert,
)->parse();
$formLookup = fn (...$a) => $form('token/introspect', TokenInfoResponseBaseIf::class, $lookupForm(...$a));
$formToken = fn ($fields) => $form('token', TokenResponseIf::class, $fields);
$putBack = fn ($fields) => ['transporter' => new WithForm($fields)];

// This SDK has no v1 calls.
$cases = [
    'introspectToken, active access token' => $lookup('lab-access-token', 'access_token'),
    'introspectToken, active refresh token' => $lookup('lab-refresh-token', 'refresh_token'),
    'introspectToken, {"active":false}' => $lookup('made-up-token', 'access_token'),
    'introspectToken, no client secret' => $lookup('lab-access-token', 'access_token', null),
    'createToken, good code' => $exchange('lab-code'),
    'createToken, unknown code' => $exchange('made-up-code'),
    'createToken, good refresh token' => $refresh('lab-refresh-token'),
    'createToken, unknown refresh token' => $refresh('made-up-token'),
    'createToken, answer without token_use' => $exchange('lab-code-guide-example'),
    'revokeToken' => fn ($c) => $c->auth->oauth->revokeToken(
        token: 'lab-refresh-token', clientID: ID, clientSecret: SECRET, tokenTypeHint: 'refresh_token'),
    'our form, lookup, active access token' => $formLookup('lab-access-token', 'access_token'),
    'our form, lookup, active access token, all fields' => $formLookup('lab-access-token-all-fields', 'access_token'),
    'our form, lookup, active refresh token' => $formLookup('lab-refresh-token', 'refresh_token'),
    'our form, lookup, {"active":false}' => $formLookup('made-up-token', 'access_token'),
    'our form, lookup, no client secret' => $formLookup('lab-access-token', 'access_token', null),
    'our form, token, good code' => $formToken($codeForm('lab-code')),
    'our form, token, unknown code' => $formToken($codeForm('made-up-code')),
    'our form, token, good refresh token' => $formToken($refreshForm('lab-refresh-token')),
    'our form, token, unknown refresh token' => $formToken($refreshForm('made-up-token')),
    'our form, token, answer without token_use' => $formToken($codeForm('lab-code-guide-example')),
    'our form, revoke' => $form('token/revoke', 'string', $lookupForm('lab-refresh-token', 'refresh_token')),
    // What the SDK's own methods would do with these answers if they sent the form.
    'form put back, introspectToken, active refresh token' => $lookup('lab-refresh-token', 'refresh_token', SECRET,
        $putBack($lookupForm('lab-refresh-token', 'refresh_token'))),
    'form put back, introspectToken, {"active":false}' => $lookup('made-up-token', 'access_token', SECRET,
        $putBack($lookupForm('made-up-token', 'access_token'))),
    'form put back, createToken, good code' => $exchange('lab-code', $putBack($codeForm('lab-code'))),
    'form put back, createToken, answer without token_use' => $exchange('lab-code-guide-example',
        $putBack($codeForm('lab-code-guide-example'))),
];

function describe($value): array
{
    return ['returned' => is_object($value) ? (new ReflectionClass($value))->getShortName() : gettype($value), 'value' => $value];
}

function describeError(Throwable $e): array
{
    $out = ['threw' => (new ReflectionClass($e))->getShortName(), 'message' => $e->getMessage()];
    if (isset($e->status)) {
        return $out + ['status' => $e->status];
    }
    return $out + ['at' => preg_replace('~^.*/vendor/~', '', $e->getFile()) . ':' . $e->getLine()];
}

$take = fn () => json_decode(file_get_contents('http://127.0.0.1:8400/take/strict'));
$seen = [];
foreach ($cases as $title => $call) {
    $take();
    try {
        $result = describe($call(new Client(baseUrl: URL)));
    } catch (Throwable $e) {
        echo "\n--- $title\n$e\n";
        $result = describeError($e);
    }
    $seen[$title] = ['requests' => $take(), 'result' => $result];
}

$version = fn ($name) => ltrim(InstalledVersions::getPrettyVersion($name), 'v');
file_put_contents(__DIR__ . '/seen.json', json_encode([
    'sdk' => "hubspot/sdk {$version('hubspot/sdk')} (Packagist)",
    'runtime' => 'PHP ' . PHP_VERSION . ", guzzle {$version('guzzlehttp/guzzle')}",
    'cases' => $seen,
], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_PRETTY_PRINT | JSON_THROW_ON_ERROR));
