import 'dart:convert';
import 'package:http/http.dart' as http;
Future<List<dynamic>> models(String session) async {
 final req=http.Request('GET',Uri.https('portal.example','/api/chat-models'))..followRedirects=false;
 req.headers['Authorization']='Bearer $session';
 final reply=await req.send().timeout(const Duration(seconds:15));
 if(reply.statusCode!=200)throw Exception('Unavailable');
 return jsonDecode(await reply.stream.bytesToString()) as List<dynamic>;
}
