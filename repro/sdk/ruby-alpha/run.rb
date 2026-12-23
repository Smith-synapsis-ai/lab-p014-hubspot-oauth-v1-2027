# Calls the OAuth methods of HubSpot's new Ruby SDK (hubspot-sdk, alpha) against the stand-in and writes seen.json.
# Start ../standin/serve.mjs first, and run ../compare.mjs after it.
# We changed expect.json twice. After the first run (https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/runs/51241052497):
# we had expected the SDK to wrap its NoMatchingPatternError in an APIConnectionError (the rescue in
# lib/hubspot_sdk/internal/transport/pooled_net_requester.rb:181), and we had not seen that it adds "?hapikey" to each
# address (lib/hubspot_sdk/client.rb:85). The stand-in did not know addresses with "?hapikey" and answered 404.
# After the second run: our correction had "?hapikey" twice in two addresses.
# Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
require 'json'
require 'net/http'
require 'uri'
require 'hubspot_sdk'

URL = 'http://127.0.0.1:8404'.freeze # the stand-in that refuses JSON on /oauth/2026-03/, as HubSpot did
APP = { client_id: 'lab-client-id', client_secret: 'lab-client-secret' }.freeze
NO_SECRET = { client_id: APP[:client_id] }.freeze
REDIRECT = 'https://app.example.com/callback'.freeze

# the SDK's own methods
lookup = lambda { |token, hint, app = APP|
  ->(c) { c.auth.oauth.introspect_token(token: token, token_type_hint: hint, **app) }
}
exchange = lambda { |code|
  ->(c) { c.auth.oauth.create_token(grant_type: :authorization_code, code: code, redirect_uri: REDIRECT, **APP) }
}
refresh = ->(token) { ->(c) { c.auth.oauth.create_token(grant_type: :refresh_token, refresh_token: token, **APP) } }

# the same calls with a form that we make ourselves, sent with the SDK's client.request and read into the SDK's own types
form = lambda { |path, model, **fields|
  lambda { |c|
    c.request(
      method: :post, path: "oauth/2026-03/#{path}",
      headers: { 'content-type' => 'application/x-www-form-urlencoded' },
      body: URI.encode_www_form(fields), model: model
    )
  }
}
form_lookup = lambda { |token, hint, app = APP|
  form.call('token/introspect', HubSpotSDK::Auth::TokenInfoResponseBaseIf, token: token, token_type_hint: hint, **app)
}
form_exchange = lambda { |code|
  form.call('token', HubSpotSDK::Auth::TokenResponseIf,
            grant_type: 'authorization_code', code: code, redirect_uri: REDIRECT, **APP)
}
form_refresh = lambda { |token|
  form.call('token', HubSpotSDK::Auth::TokenResponseIf, grant_type: 'refresh_token', refresh_token: token, **APP)
}

# This SDK has no v1 calls.
CASES = {
  'introspect_token, active access token' => lookup.call('lab-access-token', 'access_token'),
  'introspect_token, active refresh token' => lookup.call('lab-refresh-token', 'refresh_token'),
  'introspect_token, {"active":false}' => lookup.call('made-up-token', 'access_token'),
  'introspect_token, no client secret' => lookup.call('lab-access-token', 'access_token', NO_SECRET),
  'create_token, good code' => exchange.call('lab-code'),
  'create_token, unknown code' => exchange.call('made-up-code'),
  'create_token, good refresh token' => refresh.call('lab-refresh-token'),
  'create_token, unknown refresh token' => refresh.call('made-up-token'),
  'create_token, answer without token_use' => exchange.call('lab-code-guide-example'),
  'revoke_token' => lambda { |c|
    c.auth.oauth.revoke_token(token: 'lab-refresh-token', token_type_hint: 'refresh_token', **APP)
  },
  'our form, lookup, active access token' => form_lookup.call('lab-access-token', 'access_token'),
  'our form, lookup, active access token, all fields' => form_lookup.call('lab-access-token-all-fields', 'access_token'),
  'our form, lookup, active refresh token' => form_lookup.call('lab-refresh-token', 'refresh_token'),
  'our form, lookup, {"active":false}' => form_lookup.call('made-up-token', 'access_token'),
  'our form, lookup, {"active":false}, then .active' =>
    ->(c) { form_lookup.call('made-up-token', 'access_token').call(c).active },
  'our form, lookup, no client secret' => form_lookup.call('lab-access-token', 'access_token', NO_SECRET),
  'our form, token, good code' => form_exchange.call('lab-code'),
  'our form, token, unknown code' => form_exchange.call('made-up-code'),
  'our form, token, good refresh token' => form_refresh.call('lab-refresh-token'),
  'our form, token, unknown refresh token' => form_refresh.call('made-up-token'),
  'our form, token, answer without token_use' => form_exchange.call('lab-code-guide-example'),
  'our form, revoke' => form.call('token/revoke', StringIO, token: 'lab-refresh-token', token_type_hint: 'refresh_token', **APP)
}.freeze

def describe(value)
  data = value
  data = value.deep_to_h if value.respond_to?(:deep_to_h)
  data = value.string if value.is_a?(StringIO)
  { returned: value.class.name.split('::').last, value: data }
end

def describe_error(error)
  out = { threw: error.class.name.split('::').last, message: error.message }
  return out.merge(status: error.status, body: error.body) if error.respond_to?(:status) && error.status

  error.cause ? out.merge(cause: error.cause.class.name) : out
end

def take
  JSON.parse(Net::HTTP.get(URI('http://127.0.0.1:8400/take/strict')))
end

seen = CASES.to_h do |title, call|
  take
  result = begin
    describe(call.call(HubSpotSDK::Client.new(base_url: URL)))
  rescue StandardError => e
    puts "\n--- #{title}\n#{e.full_message(highlight: false)}"
    describe_error(e)
  end
  [title, { requests: take, result: result }]
end

gem_version = ->(name) { Gem.loaded_specs[name].version }
File.write(File.join(__dir__, 'seen.json'), JSON.pretty_generate(
  sdk: "hubspot-sdk #{gem_version.call('hubspot-sdk')} (RubyGems)",
  runtime: "Ruby #{RUBY_VERSION}",
  cases: seen
))
