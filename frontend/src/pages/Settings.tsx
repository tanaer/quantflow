import { useState } from 'react'
import { Card, Typography, Form, Input, Button, Switch, Select, Divider, message, Space, Tag } from 'antd'
import { SaveOutlined, ApiOutlined } from '@ant-design/icons'

const { Title, Text } = Typography
const { Option } = Select

const Settings: React.FC = () => {
  const [form] = Form.useForm()
  const [loading, setLoading] = useState(false)

  const handleSave = async (values: any) => {
    setLoading(true)
    // Simulate save
    await new Promise(resolve => setTimeout(resolve, 1000))
    setLoading(false)
    message.success('Settings saved successfully')
  }

  return (
    <div>
      <Title level={3} style={{ marginBottom: 24 }}>Settings</Title>

      {/* API Configuration */}
      <Card title={<><ApiOutlined /> API Configuration</>} style={{ marginBottom: 16 }}>
        <Form form={form} layout="vertical" onFinish={handleSave}>
          <Form.Item
            name="telegramBotToken"
            label="Telegram Bot Token"
            extra="Get from @BotFather on Telegram"
          >
            <Input.Password placeholder="Enter your Telegram Bot Token" />
          </Form.Item>

          <Form.Item
            name="telegramChatId"
            label="Telegram Chat ID"
            extra="Your personal chat ID or group ID"
          >
            <Input placeholder="Enter your Telegram Chat ID" />
          </Form.Item>

          <Divider>Data Sources</Divider>

          <Form.Item
            name="alphaVantageKey"
            label="Alpha Vantage API Key"
          >
            <Input.Password placeholder="Enter Alpha Vantage API Key (optional)" />
          </Form.Item>

          <Form.Item
            name="finnhubKey"
            label="Finnhub API Key"
          >
            <Input.Password placeholder="Enter Finnhub API Key (optional)" />
          </Form.Item>

          <Form.Item
            name="polygonKey"
            label="Polygon.io API Key"
          >
            <Input.Password placeholder="Enter Polygon.io API Key (optional)" />
          </Form.Item>

          <Form.Item>
            <Button type="primary" htmlType="submit" icon={<SaveOutlined />} loading={loading}>
              Save Settings
            </Button>
          </Form.Item>
        </Form>
      </Card>

      {/* Notification Settings */}
      <Card title="Notification Settings" style={{ marginBottom: 16 }}>
        <Space direction="vertical" style={{ width: '100%' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <Text strong>Telegram Notifications</Text>
              <br />
              <Text type="secondary">Receive alerts via Telegram</Text>
            </div>
            <Switch defaultChecked />
          </div>

          <Divider />

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <Text strong>Daily Report</Text>
              <br />
              <Text type="secondary">Receive daily signal summary</Text>
            </div>
            <Switch defaultChecked />
          </div>

          <Divider />

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <Text strong>High Confidence Alerts</Text>
              <br />
              <Text type="secondary">Only notify for signals with 80%+ confidence</Text>
            </div>
            <Switch />
          </div>
        </Space>
      </Card>

      {/* Analysis Settings */}
      <Card title="Analysis Settings">
        <Form layout="vertical">
          <Form.Item label="Minimum Confidence Threshold">
            <Select defaultValue={0.5} style={{ width: 200 }}>
              <Option value={0.3}>30%</Option>
              <Option value={0.5}>50%</Option>
              <Option value={0.7}>70%</Option>
              <Option value={0.8}>80%</Option>
            </Select>
          </Form.Item>

          <Form.Item label="Scan Interval">
            <Select defaultValue={300} style={{ width: 200 }}>
              <Option value={60}>1 minute</Option>
              <Option value={300}>5 minutes</Option>
              <Option value={600}>10 minutes</Option>
              <Option value={1800}>30 minutes</Option>
            </Select>
          </Form.Item>

          <Form.Item label="Enabled Strategies">
            <Space direction="vertical">
              <div>
                <Switch defaultChecked /> <Text>Relative Value</Text>
              </div>
              <div>
                <Switch defaultChecked /> <Text>PEG Analysis</Text>
              </div>
              <div>
                <Switch defaultChecked /> <Text>Cross Market Arbitrage</Text>
              </div>
              <div>
                <Switch defaultChecked /> <Text>Technical Patterns</Text>
              </div>
            </Space>
          </Form.Item>
        </Form>
      </Card>

      {/* Info */}
      <Card style={{ marginTop: 16 }}>
        <Space>
          <Text type="secondary">QuantFlow v1.0.0</Text>
          <Tag>Stable</Tag>
        </Space>
      </Card>
    </div>
  )
}

export default Settings
