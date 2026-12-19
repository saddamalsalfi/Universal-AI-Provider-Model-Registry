require 'json'
require 'net/http'
module UAIREG
  def self.request(path, body = nil)
    uri = URI(ENV.fetch('UAIREG_URL').delete_suffix('/') + '/v1/runtime/' + path)
    raise 'Invalid gateway' unless !uri.userinfo && (uri.scheme == 'https' || (uri.scheme == 'http' && ['localhost', '127.0.0.1'].include?(uri.host)))
    req = (body ? Net::HTTP::Post : Net::HTTP::Get).new(uri)
    req['Authorization'] = 'Bearer ' + ENV.fetch('UAIREG_API_KEY')
    req['Content-Type'] = 'application/json'
    req.body = JSON.generate(body) if body
    res = Net::HTTP.start(uri.host,uri.port,use_ssl:uri.scheme=='https',read_timeout:65) { |http| http.request(req) }
    raise 'Gateway error: ' + res.code unless res.is_a?(Net::HTTPSuccess)
    JSON.parse(res.body)
  end
  def self.models
    request('models?channel=chat&app=' + URI.encode_www_form_component(ENV.fetch('UAIREG_APP_ID')))
  end
  def self.chat(text)
    request('chat',{channel:'chat', app:ENV.fetch('UAIREG_APP_ID'), text:text}).fetch('output')
  end
  private_class_method :request
end
