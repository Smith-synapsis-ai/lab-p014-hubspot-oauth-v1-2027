# Calls the OAuth methods of HubSpot's Ruby SDK against the stand-in and writes what happened to seen.json.
# Start ../standin/serve.mjs first, and run ../compare.mjs after it.
# Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
require 'json'
require 'net/http'
require 'uri'
require 'hubspot-api-client'

URLS = { 'today' => 'http://127.0.0.1:8401', 'gone' => 'http://127.0.0.1:8402', 'gonehtml' => 'http://127.0.0.1:8403' }.freeze
APP = { client_id: 'lab-client-id', client_secret: 'lab-client-secret' }.freeze
REDIRECT = 'https://app.example.com/callback'.freeze

# The client asks for an access token or a key, also when the call is there to get the first token.
def client(url)
  Hubspot::Client.new(access_token: 'not-used', 'base_url' => url) # base_url is for api_request
end

# The generated clients take their host from their own configuration.
def api(url, name)
  api = name.reduce(client(url).oauth) { |c, part| c.public_send(part) }
  api.config.server_index = nil
  api.config.scheme = 'http'
  api.config.host = url
  api
end

def v3(url)
  api(url, %i[v3 advanced_api])
end

lookup = lambda { |token, hint, app = APP|
  ->(url) { v3(url).introspect_token(token: token, token_type_hint: hint, **app) }
}
exchange = lambda { |code|
  ->(url) { v3(url).get_token(grant_type: 'authorization_code', code: code, redirect_uri: REDIRECT, **APP) }
}
refresh = ->(token) { ->(url) { v3(url).get_token(grant_type: 'refresh_token', refresh_token: token, **APP) } }
# The SDK's own api_request, which returns the answer as it came.
raw_lookup = lambda { |token|
  lambda { |url|
    r = client(url).api_request(
      method: 'POST', path: '/oauth/2026-03/token/introspect',
      headers: { 'Content-Type' => 'application/x-www-form-urlencoded' },
      body: URI.encode_www_form(token: token, token_type_hint: 'access_token', **APP)
    )
    { status: r.code.to_i, body: JSON.parse(r.body) }
  }
}
old_lookup = ->(url) { api(url, %i[access_tokens_api]).get(token: 'lab-access-token') }
old_exchange = lambda { |url|
  api(url, %i[tokens_api]).create(grant_type: 'authorization_code', code: 'lab-code', redirect_uri: REDIRECT, **APP)
}
old_refresh = lambda { |url|
  api(url, %i[tokens_api]).create(grant_type: 'refresh_token', refresh_token: 'lab-refresh-token', **APP)
}

CASES = {
  # the new client, oauth.v3
  'introspect_token, active access token' => ['today', lookup.call('lab-access-token', 'access_token')],
  'introspect_token, active refresh token' => ['today', lookup.call('lab-refresh-token', 'refresh_token')],
  'introspect_token, {"active":false}' => ['today', lookup.call('made-up-token', 'access_token')],
  'introspect_token(...).active, {"active":false}' =>
    ['today', ->(url) { lookup.call('made-up-token', 'access_token').call(url).active }],
  'introspect_token, no client secret' =>
    ['today', lookup.call('lab-access-token', 'access_token', { client_id: APP[:client_id] })],
  'get_token, good code' => ['today', exchange.call('lab-code')],
  'get_token, unknown code' => ['today', exchange.call('made-up-code')],
  'get_token, good refresh token' => ['today', refresh.call('lab-refresh-token')],
  'get_token, unknown refresh token' => ['today', refresh.call('made-up-token')],
  'get_token, answer without token_use' => ['today', exchange.call('lab-code-guide-example')],
  'revoke_token' => ['today', lambda { |url|
    v3(url).revoke_token(token: 'lab-refresh-token', token_type_hint: 'refresh_token', **APP)
  }],
  # the answer as it came
  'api_request lookup, active access token' => ['today', raw_lookup.call('lab-access-token')],
  'api_request lookup, {"active":false}' => ['today', raw_lookup.call('made-up-token')],
  # the old client, on v1
  'access_tokens_api.get, v1 as today' => ['today', old_lookup],
  'access_tokens_api.get, v1 gone (404, JSON)' => ['gone', old_lookup],
  'access_tokens_api.get, v1 gone (404, HTML)' => ['gonehtml', old_lookup],
  'tokens_api.create, v1 as today' => ['today', old_exchange],
  'tokens_api.create, v1 gone (404, JSON)' => ['gone', old_exchange],
  'tokens_api.create, refresh, v1 as today' => ['today', old_refresh],
  'tokens_api.create, refresh, v1 gone (404, JSON)' => ['gone', old_refresh]
}.freeze

def describe(value)
  return { returned: 'nil' } if value.nil?

  { returned: value.class.name.split('::').last, value: value.to_hash }
end

def describe_error(error)
  # The headers in the message are the stand-in's, so they are left out here.
  message = error.message.sub(/\nResponse headers: .*?\nResponse body/m, "\nResponse headers: …\nResponse body")
  out = { threw: error.class.name.split('::').last, message: message }
  return out.merge(code: error.code, body: error.response_body) if error.respond_to?(:response_body)

  at = error.backtrace.first.to_s[%r{gems/[^/]+/(.+?:\d+)}, 1] || 'our own code'
  out.merge(at: at)
end

def take(mode)
  JSON.parse(Net::HTTP.get(URI("http://127.0.0.1:8400/take/#{mode}")))
end

seen = CASES.to_h do |title, (mode, call)|
  take(mode)
  result = begin
    describe(call.call(URLS[mode]))
  rescue StandardError => e
    puts "\n--- #{title}\n#{e.full_message(highlight: false)}"
    describe_error(e)
  end
  [title, { requests: take(mode), result: result }]
end

gem_version = ->(name) { Gem.loaded_specs[name].version }
File.write(File.join(__dir__, 'seen.json'), JSON.pretty_generate(
  sdk: "hubspot-api-client #{gem_version.call('hubspot-api-client')} (RubyGems)",
  runtime: "Ruby #{RUBY_VERSION}, typhoeus #{gem_version.call('typhoeus')}",
  cases: seen
))
