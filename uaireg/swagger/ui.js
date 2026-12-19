SwaggerUIBundle({
  url: "/v1/openapi.json",
  dom_id: "#swagger-ui",
  validatorUrl: null,
  deepLinking: true,
  persistAuthorization: false,
  filter: true,
  docExpansion: "list",
  defaultModelsExpandDepth: -1,
  displayRequestDuration: true,
  requestInterceptor(request) {
    if (new URL(request.url, location.origin).origin !== location.origin)
      throw new Error("Invalid API origin");
    request.redirect = "error";
    return request;
  },
});
