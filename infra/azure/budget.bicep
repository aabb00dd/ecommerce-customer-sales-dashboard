@description('Budget amount in the subscription billing currency.')
param amount int = 10

@description('Recipient for actual-spend notifications.')
param alertEmail string

@description('First day of the current UTC month, formatted as a date.')
param startDate string

@description('First day of the next UTC month, formatted as a date.')
param endDate string

resource budget 'Microsoft.Consumption/budgets@2023-05-01' = {
  name: 'olist-demo'
  properties: {
    amount: amount
    category: 'Cost'
    timeGrain: 'Monthly'
    timePeriod: {
      startDate: startDate
      endDate: endDate
    }
    notifications: {
      actual50: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 50
        thresholdType: 'Actual'
        contactEmails: [alertEmail]
      }
      actual80: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 80
        thresholdType: 'Actual'
        contactEmails: [alertEmail]
      }
      actual100: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 100
        thresholdType: 'Actual'
        contactEmails: [alertEmail]
      }
    }
  }
}
