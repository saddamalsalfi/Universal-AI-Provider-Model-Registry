require 'net/http'
require 'json'
url=URI('https://registry.example/v1/runtime/models?app=portal&channel=chat')
reply=Net::HTTP.start(url.host,url.port,use_ssl:true,read_timeout:15) do |http|
  http.get(url.request_uri, {'Authorization'=>'Bearer '+ENV.fetch('UAIREG_TOKEN')})
end
raise 'Unavailable' unless reply.code=='200'
JSON.parse(reply.body).each { |item| puts item.fetch('model') }
