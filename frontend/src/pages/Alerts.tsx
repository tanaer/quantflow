import { useState } from 'react'
import { Table, Tag, Button, Card, Typography, Modal, Form, InputNumber, Select, message, Space } from 'antd'
import { PlusOutlined, DeleteOutlined, BellOutlined } from '@ant-design/icons'
import { useAppStore } from '../stores/appStore'

const { Title, Text } = Typography
const { Option } = Select

interface Alert {
  id: string
  symbol: string
  targetPrice: number
  alertType: string
  status: string
  createdAt: string
}

const Alerts: React.FC = () => {
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [isModalVisible, setIsModalVisible] = useState(false)
  const [form] = Form.useForm()

  const handleCreateAlert = async (values: any) => {
    const newAlert: Alert = {
      id: Date.now().toString(),
      symbol: values.symbol.toUpperCase(),
      targetPrice: values.targetPrice,
      alertType: values.alertType,
      status: 'active',
      createdAt: new Date().toISOString(),
    }
    
    setAlerts([...alerts, newAlert])
    setIsModalVisible(false)
    form.resetFields()
    message.success('Alert created successfully')
  }

  const handleDeleteAlert = (id: string) => {
    setAlerts(alerts.filter(a => a.id !== id))
    message.success('Alert deleted')
  }

  const columns = [
    {
      title: 'Symbol',
      dataIndex: 'symbol',
      key: 'symbol',
      render: (text: string) => <Text strong>{text}</Text>,
    },
    {
      title: 'Type',
      dataIndex: 'alertType',
      key: 'alertType',
      render: (type: string) => (
        <Tag color={type === 'above' ? 'green' : 'red'}>
          {type === 'above' ? 'Price Above' : 'Price Below'}
        </Tag>
      ),
    },
    {
      title: 'Target Price',
      dataIndex: 'targetPrice',
      key: 'targetPrice',
      render: (price: number) => `$${price.toFixed(2)}`,
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      render: (status: string) => (
        <Tag color={status === 'active' ? 'green' : 'gray'}>
          {status.toUpperCase()}
        </Tag>
      ),
    },
    {
      title: 'Created',
      dataIndex: 'createdAt',
      key: 'createdAt',
      render: (time: string) => new Date(time).toLocaleString(),
    },
    {
      title: 'Action',
      key: 'action',
      render: (_: any, record: Alert) => (
        <Button 
          type="text" 
          danger 
          icon={<DeleteOutlined />}
          onClick={() => handleDeleteAlert(record.id)}
        >
          Delete
        </Button>
      ),
    },
  ]

  return (
    <div>
      <Space style={{ marginBottom: 16 }} justify="space-between">
        <Title level={3} style={{ margin: 0 }}>Price Alerts</Title>
        <Button 
          type="primary" 
          icon={<PlusOutlined />}
          onClick={() => setIsModalVisible(true)}
        >
          Create Alert
        </Button>
      </Space>

      <Card>
        {alerts.length === 0 ? (
          <div style={{ textAlign: 'center', padding: 40 }}>
            <BellOutlined style={{ fontSize: 48, color: '#ccc' }} />
            <p style={{ marginTop: 16, color: '#999' }}>No alerts yet. Create one to get started.</p>
          </div>
        ) : (
          <Table
            columns={columns}
            dataSource={alerts}
            rowKey="id"
            pagination={false}
          />
        )}
      </Card>

      <Modal
        title="Create Price Alert"
        open={isModalVisible}
        onCancel={() => setIsModalVisible(false)}
        footer={null}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleCreateAlert}
        >
          <Form.Item
            name="symbol"
            label="Stock Symbol"
            rules={[{ required: true, message: 'Please enter stock symbol' }]}
          >
            <Input placeholder="e.g., AAPL, MSFT, 00700.HK" />
          </Form.Item>

          <Form.Item
            name="alertType"
            label="Alert Type"
            rules={[{ required: true, message: 'Please select alert type' }]}
          >
            <Select placeholder="Select alert type">
              <Option value="above">Price Above</Option>
              <Option value="below">Price Below</Option>
            </Select>
          </Form.Item>

          <Form.Item
            name="targetPrice"
            label="Target Price"
            rules={[{ required: true, message: 'Please enter target price' }]}
          >
            <InputNumber
              style={{ width: '100%' }}
              placeholder="Enter target price"
              min={0}
              step={0.01}
              formatter={value => `$ ${value}`}
              parser={value => value?.replace(/\$\s?/g, '') as any}
            />
          </Form.Item>

          <Form.Item>
            <Button type="primary" htmlType="submit" block>
              Create Alert
            </Button>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}

export default Alerts
