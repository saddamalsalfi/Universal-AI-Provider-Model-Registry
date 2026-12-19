// reqwest with blocking, json and TLS enabled; serde_json
fn main() -> Result<(), Box<dyn std::error::Error>> {
 let client=reqwest::blocking::Client::builder().redirect(reqwest::redirect::Policy::none())
    .timeout(std::time::Duration::from_secs(15)).build()?;
 let r=client.get("https://registry.example/v1/runtime/models?app=portal&channel=chat").bearer_auth(std::env::var("UAIREG_TOKEN")?).send()?;
 if r.status().as_u16()!=200 {return Err("Unavailable".into());}
 for model in r.json::<Vec<serde_json::Value>>()? {println!("{}",model["model"]);}
 Ok(())
}
