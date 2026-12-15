import Foundation
import FoundationModels

@main struct Reader {
    static func main() async {
        do {
            guard SystemLanguageModel.default.isAvailable else {exit(1)}
            let text = String(decoding:FileHandle.standardInput.readDataToEndOfFile(),as:UTF8.self)
            let session = LanguageModelSession(instructions:"Classifique a mensagem da loja. Fone ou headset AURA. Teclado PULSE. Mouse ORBIT. Caixa de som WAVE. NONE se não mencionar produto. discount para desconto, quote para oferta ou preço, other para outros casos.")
            let choices = ["AURA","ORBIT","NONE","PULSE","WAVE"].flatMap { p in ["discount","quote","other"].map { i in p+"_"+i } }
            let schema = DynamicGenerationSchema(name:"Action",anyOf:choices)
            let r = try await session.respond(to:text,schema:GenerationSchema(root:schema,dependencies:[]),options:GenerationOptions(temperature:0.2))
            let result = try r.content.value(String.self).split(separator:"_")
            print(String(decoding:try JSONSerialization.data(withJSONObject:["sku":String(result[0]),"intent":String(result[1]),"tone":"friendly"]),as:UTF8.self))
        } catch {print(error);exit(1)}
    }
}
