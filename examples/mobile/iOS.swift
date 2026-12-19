import Foundation
struct Model: Decodable { let target_id, model: String }
func models(_ session: String) async throws -> [Model] {
    var request = URLRequest(url: URL(string:"https://portal.example/api/chat-models")!)
    request.setValue("Bearer " + session, forHTTPHeaderField: "Authorization")
    let (data, reply) = try await URLSession.shared.data(for: request)
    guard (reply as? HTTPURLResponse)?.statusCode == 200 else { throw URLError(.badServerResponse) }
    return try JSONDecoder().decode([Model].self, from: data)
}
