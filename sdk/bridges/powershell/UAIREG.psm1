function Get-UairegService {
    $uri = [Uri]$env:UAIREG_URL
    if (!$uri.IsAbsoluteUri -or $uri.UserInfo -or $uri.Query -or $uri.Fragment -or
        ($uri.Scheme -ne 'https' -and !($uri.IsLoopback -and $uri.Scheme -eq 'http'))) { throw 'Invalid URI' }
    return $uri.AbsoluteUri.TrimEnd('/') + '/v1/runtime/'
}
function Get-UairegModels {
    $url = (Get-UairegService) + 'models?channel=chat&app=' + [Uri]::EscapeDataString($env:UAIREG_APP_ID)
    Invoke-RestMethod -Uri $url -Headers @{Authorization="Bearer $env:UAIREG_API_KEY"} -MaximumRedirection 0
}
function Invoke-UairegChat {
    param([Parameter(Mandatory)][string]$Text)
    $data = @{app=$env:UAIREG_APP_ID;channel='chat';text=$Text} | ConvertTo-Json
    Invoke-RestMethod -Uri ((Get-UairegService)+'chat') -Method Post -Body $data -ContentType 'application/json; charset=utf-8' -Headers @{Authorization="Bearer $env:UAIREG_API_KEY"} -MaximumRedirection 0
}
Export-ModuleMember -Function Get-UairegModels, Invoke-UairegChat
