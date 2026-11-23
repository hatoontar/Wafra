import { SafeAreaView, StyleSheet, Text } from 'react-native';

export default function PredictionsScreen() {
  return (
    <SafeAreaView style={styles.container}>
      <Text style={styles.text}>التنبؤات</Text>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  text: { fontSize: 20, fontWeight: '600' },
});