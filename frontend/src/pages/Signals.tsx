import { useState } from 'react'
import { Table, Tag, Space, Button, Card, Typography, Select, Input, Row, Col } from 'antd'
import { FilterOutlined, ReloadOutlined, StarOutlined, StarFilled } from '@ant-design/icons'
import { useAppStore } from '../stores/appStore'

const { Title } = Typography
const { Option } = Select

const Signals: React.FC = () => {
  const { signals, fetchSignals } = useAppStore()
  const [filters, setFilters] = useState({
    signalType: '',
    direction: '',
    minConfidence: 0,
  })

  // 过滤信号
  const filteredSignals = signals.filter(signal => {
    if (filters.signalType && signal.signal_type !== filters.signalType) return false
    if (filters.direction && signal.direction !== filters.direction) return false
    if (signal.confidence < filters.minConfidence) return false
    return true
  })

  const columns = [
    {
      title: 'Symbol',
      dataIndex: 'symbol',
      key: 'symbol',
      render: (text: string, record: any) => (
        <Space>
          <strong>{text}</strong>
          <Tag color={record.market === 'us' ? 'blue' : 'orange'}>
            {record.market.toUpperCase()}
          </Tag>
        </Space>
      ),
      sorter: (a: any, b: any) => a.symbol.localeCompare(b.symbol),
    },
    {
      title: 'Type',
      dataIndex: 'signal_type',
      key: 'signal_type',
      render: (type: string) => <Tag>{type.replace('_', ' ')}</Tag>,
      filters: [
        { text: 'Relative Value', value: 'relative_value' },
        { text: 'Cross Market', value: 'cross_market' },
        { text: 'Technical', value: 'technical' },
      ],
      onFilter: (value: any, record: any) => record.signal_type === value,
    },
    {
      title: 'Signal',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true,
    },
    {
      title: 'Direction',
      dataIndex: 'direction',
      key: 'direction',
      render: (direction: string) => {
        const color = direction === 'bullish' ? 'green' : direction === 'bearish' ? 'red' : 'default'
        return <Tag color={color}>{direction.toUpperCase()}</Tag>
      },
      filters: [
        { text: 'Bullish', value: 'bullish' },
        { text: 'Bearish', value: 'bearish' },
      ],
      onFilter: (value: any, record: any) => record.direction === value,
    },
    {
      title: 'Confidence',
      dataIndex: 'confidence',
      key: 'confidence',
      render: (confidence: number) => {
        const percent = (confidence * 100).toFixed(0)
        const color = confidence >= 0.8 ? 'green' : confidence >= 0.6 ? 'orange' : 'red'
        return <Tag color={color}>{percent}%</Tag>
      },
      sorter: (a: any, b: any) => a.confidence - b.confidence,
    },
    {
      title: 'Reason',
      dataIndex: 'reason',
      key: 'reason',
      ellipsis: true,
    },
    {
      title: 'Time',
      dataIndex: 'timestamp',
      key: 'timestamp',
      render: (time: string) => new Date(time).toLocaleString(),
      sorter: (a: any, b: any) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime(),
      defaultSortOrder: 'descend',
    },
  ]

  return (
    <div>
      <Space style={{ marginBottom: 16 }} justify="space-between">
        <Title level={3} style={{ margin: 0 }}>Price Mismatch Signals</Title>
        <Button icon={<ReloadOutlined />} onClick={fetchSignals}>
          Refresh
        </Button>
      </Space>

      <Card>
        <Row gutter={16} style={{ marginBottom: 16 }}>
          <Col>
            <Select
              placeholder="Signal Type"
              style={{ width: 150 }}
              allowClear
              onChange={(value) => setFilters({ ...filters, signalType: value })}
            >
              <Option value="relative_value">Relative Value</Option>
              <Option value="cross_market">Cross Market</Option>
              <Option value="technical">Technical</Option>
            </Select>
          </Col>
          <Col>
            <Select
              placeholder="Direction"
              style={{ width: 120 }}
              allowClear
              onChange={(value) => setFilters({ ...filters, direction: value })}
            >
              <Option value="bullish">Bullish</Option>
              <Option value="bearish">Bearish</Option>
            </Select>
          </Col>
          <Col>
            <Select
              placeholder="Min Confidence"
              style={{ width: 150 }}
              allowClear
              onChange={(value) => setFilters({ ...filters, minConfidence: value || 0 })}
            >
              <Option value={0.8}>80%+</Option>
              <Option value={0.6}>60%+</Option>
              <Option value={0.4}>40%+</Option>
            </Select>
          </Col>
        </Row>

        <Table
          columns={columns}
          dataSource={filteredSignals}
          pagination={{ pageSize: 20 }}
          rowKey="id"
        />
      </Card>
    </div>
  )
}

export default Signals
