using './acr.bicep'

param acrName = 'workforceacr'
param sku = 'Basic'
// Optional: set to your user/service principal objectId to grant AcrPush
param pushPrincipalId = ''
