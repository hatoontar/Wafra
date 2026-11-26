import { ScrollView, StyleSheet, View } from 'react-native';
import CategoryForecastCard from '../../components/farmer/CategoryForecastCard';
import CropForecastCard from '../../components/farmer/CropForecastCard';
import FarmerHeader from '../../components/farmer/FarmerHeader';

export default function PredictionsScreen() {
  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={styles.content}
      showsVerticalScrollIndicator={false}
    >
      <FarmerHeader title="التنبؤات" subtitle="توقعات الطلب في السوق" />

      <View style={styles.body}>
        <CropForecastCard
          title="توقع الطلب في السوق"
          kind="market"
          emptyText="لا تتوفر توقعات السوق حاليًا."
        />

        <CategoryForecastCard />
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F4F7F5',
  },

  content: {
    paddingBottom: 130, // keeps content clear of the floating tab bar
  },

  body: {
    paddingHorizontal: 20,
    paddingTop: 20,
  },
});
