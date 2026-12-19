package io.uaireg;

import java.net.URI;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class UairegConfiguration {
    @Bean
    public Client uairegClient(){
        return new Client(URI.create(System.getenv("UAIREG_URL")),System.getenv("UAIREG_API_KEY"));
    }
}
